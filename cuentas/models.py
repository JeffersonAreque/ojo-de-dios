from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class Usuario(AbstractUser):
    class Rol(models.TextChoices):
        TECNICO = "tecnico", "Técnico / Operador de dron"
        ANALISTA = "analista", "Analista forestal"
        CONCESIONARIO = "concesionario", "Concesionario"

    rol = models.CharField(max_length=20, choices=Rol.choices, default=Rol.CONCESIONARIO)
    concesionaria = models.ForeignKey(
        "concesiones.Concesionaria",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="usuarios",
        help_text="Solo para usuarios con rol concesionario.",
    )
    telefono = models.CharField(max_length=20, blank=True)

    class Meta:
        db_table = "usuario"

    @property
    def es_tecnico(self):
        return self.rol == self.Rol.TECNICO or self.is_superuser

    @property
    def es_analista(self):
        return self.rol == self.Rol.ANALISTA or self.is_superuser

    @property
    def es_concesionario(self):
        return self.rol == self.Rol.CONCESIONARIO and not self.is_superuser


class IntentoAcceso(models.Model):
    """Cada intento de inicio de sesion, exitoso o fallido (limite de intentos y auditoria).

    Guarda el usuario normalizado (exista o no, ver usuario_canonico) y la IP: son datos personales,
    por eso se borran solos a los 30 dias (cuentas/acceso.py).
    """

    usuario = models.CharField(max_length=150, db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    exito = models.BooleanField(default=False)
    creado = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        db_table = "intento_acceso"
        ordering = ["-creado"]
        verbose_name = "intento de acceso"
        verbose_name_plural = "intentos de acceso"

    def __str__(self):
        return f"{self.usuario} · {'correcto' if self.exito else 'fallido'} · {self.creado:%d/%m/%Y %H:%M}"
