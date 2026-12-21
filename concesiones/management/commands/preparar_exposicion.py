"""Deja la demo en su punto de partida, cuantas veces haga falta.

Uso:
    python manage.py preparar_exposicion

Quedan los usuarios de demostración, la concesión "Zona de estudio (imágenes reales Sentinel-2)" con su
polígono y los vuelos del 24/08/2022 y del 29/08/2023 con sus imágenes, sin análisis ni alertas. Si la
concesión ya existía, se borra con todo lo suyo y se vuelve a crear. No toca otras concesiones, no cambia
contraseñas y no cierra sesiones.
"""
from django.conf import settings
from django.core.management.base import CommandError
from django.db import transaction
from django.db.models import Q

from alertas.models import Alerta
from analisis.models import Analisis
from concesiones.models import Concesion
from vuelos.models import Imagen, Vuelo

from .cargar_demo import CODIGO_REAL, NOMBRE_REAL, VUELOS_REALES
from .cargar_demo import Command as CargarDemo


class Command(CargarDemo):
    help = "Deja la demo lista para exponer: concesión y dos vuelos reales, sin análisis ni alertas."

    def add_arguments(self, parser):
        """Sin opciones: siempre deja el mismo punto de partida."""

    def handle(self, *args, **opciones):
        # Borra datos y crea usuarios con una clave conocida: nunca en un servidor real.
        if not settings.DEMO_HABILITADA:
            raise CommandError("La exposición solo se prepara en desarrollo (DEBUG=1).")
        # Todo o nada: si algo falla, queda la demo anterior.
        with transaction.atomic():
            empresa, clave_admin = self.asegurar_usuarios(rotar_admin=False)
            self._borrar_zona()
            concesion = self.crear_zona_real(empresa, VUELOS_REALES[:2])

        fechas = " y ".join(f"{fecha:%d/%m/%Y}" for fecha, _ in VUELOS_REALES[:2])
        self.stdout.write(self.style.SUCCESS("Lista para exponer."))
        self.stdout.write(f"Concesión: {concesion.nombre}. Vuelos: {fechas}. Sin análisis ni alertas.")
        if clave_admin:
            self.stdout.write(f"Administrador: admin (contraseña generada: {clave_admin}). Anótala; no se vuelve a mostrar.")
        else:
            self.stdout.write("Las contraseñas y las sesiones abiertas no cambiaron.")

    def _borrar_zona(self):
        # También por nombre: en la demo en vivo el código de contrato se escribe a mano.
        zonas = Concesion.objects.filter(Q(codigo_contrato=CODIGO_REAL) | Q(nombre__iexact=NOMBRE_REAL))
        analisis = Analisis.objects.filter(concesion__in=zonas)
        imagenes = Imagen.objects.filter(vuelo__concesion__in=zonas)
        archivos = [i.archivo for i in imagenes] + [a.imagen_resultado for a in analisis if a.imagen_resultado]

        # Las claves foráneas son PROTECT: de lo más dependiente a lo menos (avisos y revisiones van en cascada).
        Alerta.objects.filter(concesion__in=zonas).delete()
        analisis.delete()
        imagenes.delete()
        Vuelo.objects.filter(concesion__in=zonas).delete()
        zonas.delete()
        # Los archivos, solo cuando la base ya confirmó: borrarlos antes no tendría vuelta atrás.
        transaction.on_commit(lambda: [a.storage.delete(a.name) for a in archivos])
