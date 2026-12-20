"""Limite de intentos de inicio de sesion (M6 de la auditoria).

Regla: dentro de una ventana de LOGIN_VENTANA_MINUTOS,
  - un usuario se bloquea tras LOGIN_MAX_INTENTOS fallos seguidos (un ingreso correcto
    reinicia los fallos de la IP desde la que se hizo), y
  - una IP se bloquea tras LOGIN_MAX_INTENTOS_POR_IP fallos, aunque cada uno sea con
    un usuario distinto (ataque de "una clave comun contra muchas cuentas").

Desde una IP donde el usuario YA inicio sesion antes (ultimos 30 dias), el limite por usuario
solo cuenta los fallos de esa misma IP: asi un atacante no puede dejar fuera al usuario
legitimo fallando a proposito desde otro lugar.

El usuario se normaliza igual que lo hace Django antes de authenticate() (sin espacios y en
forma Unicode NFKC): si no, "ana ", " ana" o "\uff41na" contarian aparte y el limite se
esquivaria.

Los intentos se guardan en PostgreSQL y no en memoria: asi el limite vale aunque haya
varios procesos del servidor. Mientras dura el bloqueo ni siquiera se comprueba la clave,
y el mensaje es el mismo exista o no el usuario.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm, UsernameField
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.dispatch import receiver
from django.shortcuts import redirect
from django.utils import timezone

from .models import IntentoAcceso

RETENCION = timedelta(days=30)


def ip_de(request):
    """IP del cliente. Detras de un proxy, LOGIN_IP_CABECERA indica la cabecera que este agrega.

    Se toma la ULTIMA entrada: en X-Forwarded-For las primeras las escribe el propio cliente
    (podria inventarse una IP por intento); la ultima la agrega nuestro proxy y es confiable.
    Supone un solo proxy delante de la app.
    """
    if request is None:
        return None
    cabecera = getattr(settings, "LOGIN_IP_CABECERA", None)
    if cabecera and request.META.get(cabecera):
        return request.META[cabecera].split(",")[-1].strip()
    return request.META.get("REMOTE_ADDR")


def usuario_canonico(valor):
    """El usuario tal como lo recibe authenticate(): la misma limpieza que el formulario de ingreso."""
    return (UsernameField().to_python(valor or "") or "")[:150]


def esta_bloqueado(usuario, ip):
    usuario = usuario_canonico(usuario)
    ahora = timezone.now()
    desde = ahora - timedelta(minutes=settings.LOGIN_VENTANA_MINUTOS)
    # Un ingreso correcto reinicia los fallos de ESA IP: no limpia los de un atacante en otra.
    ultimo_exito = (IntentoAcceso.objects.filter(usuario=usuario, ip=ip, exito=True, creado__gte=desde)
                    .values_list("creado", flat=True).first())
    fallos = IntentoAcceso.objects.filter(usuario=usuario, exito=False, creado__gte=desde)
    if ultimo_exito:
        fallos = fallos.filter(creado__gt=ultimo_exito)
    ip_conocida = bool(ip) and IntentoAcceso.objects.filter(
        usuario=usuario, ip=ip, exito=True, creado__gte=ahora - RETENCION).exists()
    if ip_conocida:
        fallos = fallos.filter(ip=ip)
    if fallos.count() >= settings.LOGIN_MAX_INTENTOS:
        return True
    return bool(ip) and IntentoAcceso.objects.filter(
        ip=ip, exito=False, creado__gte=desde).count() >= settings.LOGIN_MAX_INTENTOS_POR_IP


class LimiteDeIntentos:
    """Mixin para los formularios de ingreso: revisa el bloqueo ANTES de comprobar la clave."""

    def clean(self):
        if esta_bloqueado(self.data.get("username", ""), ip_de(self.request)):
            raise ValidationError(
                f"Demasiados intentos fallidos. Espera {settings.LOGIN_VENTANA_MINUTOS} minutos "
                "e inténtalo de nuevo.", code="bloqueado")
        return super().clean()


class VistaIngreso(LoginView):
    """Login que, con la sesión ya iniciada, lleva al inicio en vez de mostrar una página vacía.

    Ignora "next" a propósito: si redirigiera ahí, otro sitio sabría si su visitante tiene
    sesión aquí con <img src=".../login/?next=/static/icono.png"> (lo advierte la
    documentación de Django sobre redirect_authenticated_user).
    """

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(settings.LOGIN_REDIRECT_URL)
        return super().dispatch(request, *args, **kwargs)


class FormularioIngreso(LimiteDeIntentos, AuthenticationForm):
    error_messages = {**AuthenticationForm.error_messages, "invalid_login": "Usuario o contraseña incorrectos."}


class FormularioIngresoAdmin(LimiteDeIntentos, AdminAuthenticationForm):
    pass


@receiver(user_login_failed)
def registrar_fallo(sender, credentials, request=None, **kwargs):
    IntentoAcceso.objects.create(usuario=usuario_canonico(credentials.get("username")), ip=ip_de(request))
    # Retencion: los intentos son datos personales (usuario e IP) y no se guardan mas de 30 dias.
    IntentoAcceso.objects.filter(creado__lt=timezone.now() - RETENCION).delete()


@receiver(user_logged_in)
def registrar_exito(sender, request, user, **kwargs):
    IntentoAcceso.objects.create(usuario=usuario_canonico(user.get_username()), ip=ip_de(request), exito=True)
