"""Limite de intentos de inicio de sesion (M6 de la auditoria).

Regla: dentro de una ventana de LOGIN_VENTANA_MINUTOS,
  - un usuario se bloquea tras LOGIN_MAX_INTENTOS fallos seguidos (un ingreso correcto
    reinicia su cuenta de fallos), y
  - una IP se bloquea tras LOGIN_MAX_INTENTOS_POR_IP fallos, aunque cada uno sea con
    un usuario distinto (ataque de "una clave comun contra muchas cuentas").

Los intentos se guardan en PostgreSQL y no en memoria: asi el limite vale aunque haya
varios procesos del servidor. Mientras dura el bloqueo ni siquiera se comprueba la clave,
y el mensaje es el mismo exista o no el usuario.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.exceptions import ValidationError
from django.dispatch import receiver
from django.utils import timezone

from .models import IntentoAcceso

RETENCION = timedelta(days=30)


def ip_de(request):
    """IP del cliente. Detras de un proxy, LOGIN_IP_CABECERA indica la cabecera confiable."""
    if request is None:
        return None
    cabecera = getattr(settings, "LOGIN_IP_CABECERA", None)
    if cabecera and request.META.get(cabecera):
        return request.META[cabecera].split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def esta_bloqueado(usuario, ip):
    desde = timezone.now() - timedelta(minutes=settings.LOGIN_VENTANA_MINUTOS)
    ultimo_exito = (IntentoAcceso.objects.filter(usuario=usuario, exito=True, creado__gte=desde)
                    .values_list("creado", flat=True).first())
    fallos = IntentoAcceso.objects.filter(usuario=usuario, exito=False, creado__gte=desde)
    if ultimo_exito:
        fallos = fallos.filter(creado__gt=ultimo_exito)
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


class FormularioIngreso(LimiteDeIntentos, AuthenticationForm):
    error_messages = {**AuthenticationForm.error_messages, "invalid_login": "Usuario o contraseña incorrectos."}


class FormularioIngresoAdmin(LimiteDeIntentos, AdminAuthenticationForm):
    pass


@receiver(user_login_failed)
def registrar_fallo(sender, credentials, request=None, **kwargs):
    IntentoAcceso.objects.create(usuario=credentials.get("username", "")[:150], ip=ip_de(request))
    # Retencion: los intentos son datos personales (usuario e IP) y no se guardan mas de 30 dias.
    IntentoAcceso.objects.filter(creado__lt=timezone.now() - RETENCION).delete()


@receiver(user_logged_in)
def registrar_exito(sender, request, user, **kwargs):
    IntentoAcceso.objects.create(usuario=user.get_username(), ip=ip_de(request), exito=True)
