"""Carga datos de ejemplo para la demostracion.

Uso:
    python manage.py cargar_demo             # base para la demo en vivo: usuarios y empresa ficticia
    python manage.py cargar_demo --completa  # ademas, la zona de estudio con sus 3 vuelos reales
    python manage.py cargar_demo --analizar  # ademas, el analisis del ultimo par de vuelos
    python manage.py cargar_demo --sintetica # escena sintetica (la usan las pruebas automaticas)

Las imagenes de la demo son recortes reales de Sentinel-2 L2A en color verdadero (agosto de 2022,
2023 y 2024) sobre el frente minero de La Pampa, Madre de Dios; ver concesiones/demo_sentinel2/LEEME.md.
Contienen datos Copernicus Sentinel modificados. En la demo simulan los vuelos del dron.
"""
import secrets
from datetime import date
from pathlib import Path

import cv2
from django.conf import settings
from django.core.files import File
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from analisis.servicio import ejecutar_analisis
from analisis.sintetico import generar_par
from concesiones.models import Concesion, Concesionaria
from cuentas.models import Usuario
from vuelos.georef import convertir_a_png, limites_geotiff
from vuelos.models import Imagen, Vuelo

CLAVE_DEMO = "demo1234"
CARPETA_REAL = Path(__file__).resolve().parents[2] / "demo_sentinel2"
VUELOS_REALES = [(date(2022, 8, 24), "sentinel2_2022-08-24.tif"), (date(2023, 8, 29), "sentinel2_2023-08-29.tif"),
                 (date(2024, 8, 13), "sentinel2_2024-08-13.tif")]
FUENTE_REAL = "Sentinel-2 L2A (Copernicus), color verdadero, 10 m"

# Zona de estudio real: borde norte del frente minero de La Pampa (Madre de Dios). La concesion y su
# titular son ficticios; las imagenes, reales.
CODIGO_REAL = "ZONA-ESTUDIO-S2-01"
NOMBRE_REAL = "Zona de estudio (imágenes reales Sentinel-2)"
LIMITE_REAL = [
    [-69.8990, -12.9900], [-69.8800, -12.9880], [-69.8745, -13.0020],
    [-69.8830, -13.0140], [-69.9000, -13.0110],
]

# Escena sintetica de las pruebas (concesion ficticia junto a la RN Tambopata)
LIMITE_DEMO = [
    [-69.2985, -12.8005], [-69.2715, -12.8010], [-69.2700, -12.8180],
    [-69.2760, -12.8295], [-69.2990, -12.8290],
]
MARGEN = 0.0015


class Command(BaseCommand):
    help = "Crea usuarios, una concesion y dos vuelos de ejemplo."

    def add_arguments(self, parser):
        parser.add_argument("--completa", action="store_true",
                            help="Crea tambien la zona de estudio con sus 3 vuelos reales de Sentinel-2.")
        parser.add_argument("--analizar", action="store_true",
                            help="Ejecuta tambien el analisis del ultimo par de vuelos (implica --completa).")
        parser.add_argument("--sintetica", action="store_true",
                            help="Usa la escena sintetica en lugar de las imagenes reales (pruebas automaticas).")

    def handle(self, *args, **opciones):
        # Crea usuarios con una clave conocida: nunca en un servidor real.
        if not settings.DEMO_HABILITADA:
            raise CommandError("Los datos de demostración solo se cargan en desarrollo (DEBUG=1).")
        self._cargar(opciones)

    @transaction.atomic
    def _cargar(self, opciones):
        empresa, clave_admin = self.asegurar_usuarios(rotar_admin=True)
        concesion = None
        if opciones["sintetica"]:
            concesion = self._escena_sintetica(empresa)
        elif opciones["completa"] or opciones["analizar"]:
            concesion = self.crear_zona_real(empresa, VUELOS_REALES)

        if opciones["analizar"] and concesion:
            # Primer par de fechas (2022 -> 2023 en la zona real). De 2023 a 2024 la cobertura NETA sube,
            # porque se revegetan pozas mineras antiguas, aunque haya pérdida nueva: es más claro el primer par.
            imagenes = list(Imagen.objects.filter(vuelo__concesion=concesion).order_by("vuelo__fecha_vuelo"))
            analisis = ejecutar_analisis(concesion, imagenes[0], imagenes[1], Usuario.objects.get(username="analista"))
            self.stdout.write(f"Análisis {analisis.pk}: {analisis.mensaje}")
        if not concesion:
            self.stdout.write("Para la demo en vivo: el administrador registra la concesión y el técnico sube "
                              "los vuelos desde concesiones/demo_sentinel2/, en la carpeta del proyecto.")

        self.stdout.write(self.style.SUCCESS(
            f"Listo. Usuarios de demostración: analista, tecnico, cliente (contraseña: {CLAVE_DEMO})"
        ))
        if clave_admin:
            self.stdout.write(f"Administrador: admin (contraseña generada: {clave_admin}). Anótala; no se vuelve a mostrar.")
        else:
            self.stdout.write("Administrador: admin (ya existía; su contraseña no cambió).")

    def asegurar_usuarios(self, rotar_admin):
        """Crea la empresa y los usuarios que falten; devuelve la empresa y la clave del admin si se generó una.

        A un usuario que ya existe nunca se le cambia la clave, salvo con rotar_admin: un superusuario
        con la clave pública de la demo recibe una nueva (y eso cierra sus sesiones).
        """
        # Empresa claramente ficticia: el repositorio es publico y la demo se proyecta.
        empresa, _ = Concesionaria.objects.get_or_create(
            ruc="20000000001",
            defaults={"razon_social": "Bosques de Ejemplo S.A.C. (empresa ficticia)",
                      "contacto": "Gerencia de operaciones (ficticia)", "plan": Concesionaria.Plan.PRO},
        )

        usuarios = {
            "admin": dict(rol=Usuario.Rol.ANALISTA, first_name="Administrador", is_superuser=True, is_staff=True),
            "analista": dict(rol=Usuario.Rol.ANALISTA, first_name="Ana", last_name="Analista"),
            "tecnico": dict(rol=Usuario.Rol.TECNICO, first_name="Tomás", last_name="Técnico"),
            # El correo es de un dominio reservado (.example): en la demo el aviso sale por la consola.
            "cliente": dict(rol=Usuario.Rol.CONCESIONARIO, first_name="Carla", last_name="Concesionaria",
                            concesionaria=empresa, email="carla@bosques-de-ejemplo.example"),
        }
        clave_admin = None
        for nombre, datos in usuarios.items():
            u, creado = Usuario.objects.get_or_create(username=nombre, defaults=datos)
            if not u.email and datos.get("email"):  # bases de demo anteriores a RF-08
                u.email = datos["email"]
                u.save(update_fields=["email"])
            # El superusuario nunca nace con la clave pública de la demo.
            if u.is_superuser and (creado or (rotar_admin and u.check_password(CLAVE_DEMO))):
                clave_admin = secrets.token_urlsafe(9)
                u.set_password(clave_admin)
                u.save()
            elif creado:
                u.set_password(CLAVE_DEMO)
                u.save()

        return empresa, clave_admin

    def crear_zona_real(self, empresa, vuelos):
        concesion, creada = Concesion.objects.get_or_create(
            codigo_contrato=CODIGO_REAL,
            defaults={"concesionaria": empresa, "nombre": NOMBRE_REAL,
                      "tipo": Concesion.Tipo.ECOTURISMO, "sector": "Frente minero de La Pampa, Madre de Dios",
                      "limite": LIMITE_REAL},
        )
        if creada:
            tecnico = Usuario.objects.get(username="tecnico")
            for fecha, nombre in vuelos:
                vuelo = Vuelo.objects.create(concesion=concesion, operador=tecnico, fecha_vuelo=fecha,
                                             dron=FUENTE_REAL, altitud_m=None)
                # El mismo camino que un GeoTIFF subido por el tecnico: limites leidos del archivo y PNG.
                with open(CARPETA_REAL / nombre, "rb") as f:
                    limites = limites_geotiff(f)
                    png = convertir_a_png(File(f, name=nombre))
                imagen = Imagen(vuelo=vuelo, fuente=Imagen.Fuente.SATELITE, **limites)
                imagen.archivo.save(png.name, png, save=False)
                imagen.ancho_px, imagen.alto_px = imagen.archivo.width, imagen.archivo.height
                imagen.save()
        return concesion

    def _escena_sintetica(self, empresa):
        concesion, creada = Concesion.objects.get_or_create(
            codigo_contrato="17-TAM/C-ECO-DEMO-01",
            defaults={"concesionaria": empresa, "nombre": "Concesión Bajo Tambopata (demo)",
                      "tipo": Concesion.Tipo.ECOTURISMO, "sector": "Margen izquierda del río Tambopata",
                      "limite": LIMITE_DEMO},
        )
        if creada:
            caja = concesion.caja
            limites = dict(norte=caja["norte"] + MARGEN, sur=caja["sur"] - MARGEN,
                           este=caja["este"] + MARGEN, oeste=caja["oeste"] - MARGEN)
            antes, despues = generar_par()
            tecnico = Usuario.objects.get(username="tecnico")
            for fecha, img in [(date(2026, 8, 14), antes), (date(2026, 10, 12), despues)]:
                vuelo = Vuelo.objects.create(concesion=concesion, operador=tecnico, fecha_vuelo=fecha,
                                             dron="DJI Mavic 3 Multispectral", altitud_m=120)
                _, png = cv2.imencode(".png", img)
                imagen = Imagen(vuelo=vuelo, ancho_px=img.shape[1], alto_px=img.shape[0], **limites)
                imagen.archivo.save(f"demo_{fecha:%Y%m%d}.png", ContentFile(png.tobytes()), save=True)
        return concesion
