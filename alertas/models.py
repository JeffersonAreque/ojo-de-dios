from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models, transaction
from django.utils import timezone

from .avisos import enviar_aviso_por_correo


class AlertaYaRevisada(Exception):
    """El estado de la alerta cambió desde que el analista la abrió (otro analista decidió antes)."""


class Alerta(models.Model):
    class Gravedad(models.TextChoices):
        BAJA = "baja", "Baja"
        MEDIA = "media", "Media"
        ALTA = "alta", "Alta"

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente de revisión"
        CONFIRMADA = "confirmada", "Confirmada"
        DESCARTADA = "descartada", "Descartada"

    class TipoCambio(models.TextChoices):
        CLARO = "claro", "Claro en el dosel"
        TROCHA = "trocha", "Posible trocha"
        PERDIDA = "perdida", "Pérdida de cobertura extensa"

    analisis = models.ForeignKey("analisis.Analisis", on_delete=models.CASCADE, related_name="alertas")
    concesion = models.ForeignKey("concesiones.Concesion", on_delete=models.PROTECT, related_name="alertas")
    latitud = models.FloatField()
    longitud = models.FloatField()
    poligono = models.JSONField(help_text="Contorno del cambio detectado, [[lon, lat], ...]")
    area_m2 = models.FloatField()
    tipo_cambio = models.CharField(max_length=20, choices=TipoCambio.choices)
    gravedad = models.CharField(max_length=10, choices=Gravedad.choices)
    dentro_concesion = models.BooleanField(default=True)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="alertas_revisadas"
    )
    fecha_revision = models.DateTimeField(null=True, blank=True)
    comentario = models.TextField(blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "alerta"
        ordering = ["-creado"]

    def __str__(self):
        return f"Alerta {self.pk} · {self.get_gravedad_display()} · {self.concesion.nombre}"

    @property
    def fecha_deteccion(self):
        return self.analisis.imagen_despues.vuelo.fecha_vuelo

    @property
    def area_ha(self):
        return round(self.area_m2 / 10_000, 2)

    @property
    def ubicacion_texto(self):
        return "Dentro de la concesión" if self.dentro_concesion else "Perímetro (zona de amortiguamiento)"

    def revisar(self, usuario, confirmar, comentario=""):
        """Primera decisión del analista sobre una alerta pendiente."""
        nuevo = self.Estado.CONFIRMADA if confirmar else self.Estado.DESCARTADA
        self._decidir(usuario, nuevo, comentario, estado_visto=self.Estado.PENDIENTE)

    def corregir(self, usuario, comentario, estado_visto):
        """Invierte una decisión ya tomada (confirmada <-> descartada). El motivo es obligatorio."""
        if not comentario.strip():
            raise ValueError("Una corrección necesita un motivo.")
        if estado_visto == self.Estado.PENDIENTE:
            raise AlertaYaRevisada  # una alerta pendiente se revisa, no se corrige
        nuevo = self.Estado.DESCARTADA if estado_visto == self.Estado.CONFIRMADA else self.Estado.CONFIRMADA
        self._decidir(usuario, nuevo, comentario.strip(), estado_visto=estado_visto)

    def _decidir(self, usuario, nuevo, comentario, estado_visto):
        # select_for_update bloquea la fila hasta el final de la transacción: si dos analistas
        # deciden a la vez, el segundo espera y luego ve el estado ya cambiado.
        with transaction.atomic():
            actual = Alerta.objects.select_for_update().get(pk=self.pk)
            if actual.estado != estado_visto:
                raise AlertaYaRevisada
            self.estado = nuevo
            self.revisado_por = usuario
            self.fecha_revision = timezone.now()
            self.comentario = comentario
            self.save(update_fields=["estado", "revisado_por", "fecha_revision", "comentario"])
            RevisionAlerta.objects.create(alerta=self, estado_anterior=actual.estado, estado_nuevo=nuevo,
                                          revisado_por=usuario, comentario=comentario, fecha=self.fecha_revision)
            if nuevo == self.Estado.CONFIRMADA:
                self._avisar_al_concesionario()

    def _avisar_al_concesionario(self):
        """RF-08: un aviso en el sistema para cada usuario de la concesionaria y un correo a quien tenga.

        El correo sale solo si la transacción se confirma (on_commit): nunca se avisa de una decisión
        que no quedó guardada. Si la alerta se vuelve a confirmar tras una corrección, el aviso se renueva.
        """
        destinatarios = list(get_user_model().objects.filter(
            rol=get_user_model().Rol.CONCESIONARIO, concesionaria_id=self.concesion.concesionaria_id, is_active=True))
        Aviso.objects.filter(alerta=self).delete()
        Aviso.objects.bulk_create([Aviso(usuario=u, alerta=self) for u in destinatarios])
        correos = [u.email for u in destinatarios if u.email]
        if correos:
            transaction.on_commit(lambda: enviar_aviso_por_correo(self, correos))


class RevisionAlerta(models.Model):
    """Historial inmutable de las decisiones sobre una alerta (quién, cuándo, de qué estado a cuál y por qué)."""

    alerta = models.ForeignKey(Alerta, on_delete=models.CASCADE, related_name="revisiones")
    estado_anterior = models.CharField(max_length=20, choices=Alerta.Estado.choices)
    estado_nuevo = models.CharField(max_length=20, choices=Alerta.Estado.choices)
    revisado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    comentario = models.TextField(blank=True)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "revision_alerta"
        ordering = ["fecha"]
        verbose_name = "revisión de alerta"
        verbose_name_plural = "revisiones de alertas"

    def __str__(self):
        return f"Alerta {self.alerta_id}: {self.estado_anterior} → {self.estado_nuevo}"


class Aviso(models.Model):
    """RF-08: aviso al concesionario de que el analista confirmó una alerta de su concesión."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="avisos")
    alerta = models.ForeignKey(Alerta, on_delete=models.CASCADE, related_name="avisos")
    creado = models.DateTimeField(default=timezone.now)
    leido = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-creado"]
        constraints = [models.UniqueConstraint(fields=["usuario", "alerta"], name="un_aviso_por_alerta_y_usuario")]
        indexes = [models.Index(fields=["usuario", "leido"])]

    def __str__(self):
        return f"Aviso a {self.usuario} de la alerta {self.alerta_id}"
