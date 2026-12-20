import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.utils import timezone

from concesiones.geo import metros_por_grado_lon


def ruta_imagen(instancia, nombre_original):
    """vuelos/AAAA/MM/<uuid>.<ext>: el nombre original (que puede revelar al cliente) no se guarda."""
    extension = Path(nombre_original).suffix.lower()
    return f"vuelos/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{extension}"


class Vuelo(models.Model):
    concesion = models.ForeignKey("concesiones.Concesion", on_delete=models.PROTECT, related_name="vuelos")
    operador = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="vuelos")
    fecha_vuelo = models.DateField()
    dron = models.CharField(max_length=80, blank=True, help_text="Modelo del dron o fuente de la imagen.")
    altitud_m = models.PositiveIntegerField(null=True, blank=True)
    observaciones = models.TextField(blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "vuelo"
        ordering = ["-fecha_vuelo"]

    def __str__(self):
        return f"{self.concesion.nombre} - {self.fecha_vuelo:%d/%m/%Y}"


class Imagen(models.Model):
    class Fuente(models.TextChoices):
        DRON = "dron", "Ortomosaico de dron"
        SATELITE = "satelite", "Imagen satelital"

    vuelo = models.ForeignKey(Vuelo, on_delete=models.PROTECT, related_name="imagenes")
    archivo = models.ImageField(upload_to=ruta_imagen)
    fuente = models.CharField(max_length=20, choices=Fuente.choices, default=Fuente.DRON)
    # Limites geograficos de la imagen (georreferenciacion)
    norte = models.FloatField()
    sur = models.FloatField()
    este = models.FloatField()
    oeste = models.FloatField()
    ancho_px = models.PositiveIntegerField(default=0)
    alto_px = models.PositiveIntegerField(default=0)
    subido = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "imagen"
        ordering = ["-vuelo__fecha_vuelo"]
        verbose_name_plural = "imágenes"

    def __str__(self):
        return f"Imagen {self.pk} · {self.vuelo}"

    @property
    def resolucion_m(self):
        """Metros por pixel (en sentido este-oeste), calculados de la georreferencia; None si no hay datos."""
        if not self.ancho_px:
            return None
        lat_media = (self.norte + self.sur) / 2
        return (self.este - self.oeste) * metros_por_grado_lon(lat_media) / self.ancho_px

    @property
    def limites_leaflet(self):
        return [[self.sur, self.oeste], [self.norte, self.este]]
