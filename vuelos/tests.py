import io
import shutil
import tempfile
from io import StringIO

import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from PIL import Image, TiffImagePlugin

from concesiones.models import Concesion
from cuentas.models import Usuario

from .georef import limites_geotiff
from .models import Imagen

MEDIA_TEMPORAL = tempfile.mkdtemp()


def geotiff(oeste, norte, paso=0.0001, ancho=300, alto=300):
    img = Image.fromarray((np.random.rand(alto, ancho, 3) * 255).astype("uint8"))
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[33550] = (paso, paso, 0.0)
    tags.tagtype[33550] = 12
    tags[33922] = (0.0, 0.0, 0.0, oeste, norte, 0.0)
    tags.tagtype[33922] = 12
    salida = io.BytesIO()
    img.save(salida, format="TIFF", tiffinfo=tags)
    return SimpleUploadedFile("sentinel.tif", salida.getvalue(), "image/tiff")


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class RegistroVueloTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", "--sintetica", stdout=StringIO())

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)

    def setUp(self):
        self.client.force_login(Usuario.objects.get(username="tecnico"))
        self.concesion = Concesion.objects.get()

    def test_geotiff_completa_los_limites_y_se_guarda_como_png(self):
        r = self.client.post(reverse("vuelos:nuevo"), {
            "vuelo-concesion": self.concesion.pk, "vuelo-fecha_vuelo": "2026-10-20",
            "img-fuente": "satelite", "img-archivo": geotiff(-69.29, -12.805),
        })
        self.assertEqual(r.status_code, 302)
        img = Imagen.objects.latest("pk")
        self.assertTrue(img.archivo.name.endswith(".png"))
        self.assertAlmostEqual(img.norte, -12.805)
        self.assertAlmostEqual(img.sur, -12.835)
        self.assertEqual((img.ancho_px, img.alto_px), (300, 300))

    def test_rechaza_imagen_fuera_de_la_concesion(self):
        r = self.client.post(reverse("vuelos:nuevo"), {
            "vuelo-concesion": self.concesion.pk, "vuelo-fecha_vuelo": "2026-10-20",
            "img-fuente": "satelite", "img-archivo": geotiff(-70.5, -11.0),
        })
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "no cubre ninguna parte")


def tiff_con_tags(tags_extra, ancho=100, alto=50):
    """TIFF de prueba con las etiquetas GeoTIFF indicadas: {tag: (tipo, valores)}."""
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    for tag, (tipo, valores) in tags_extra.items():
        tags[tag] = valores
        tags.tagtype[tag] = tipo
    salida = io.BytesIO()
    Image.new("RGB", (ancho, alto)).save(salida, format="TIFF", tiffinfo=tags)
    salida.seek(0)
    return salida


DOUBLE, SHORT = 12, 3
PASO = 0.001  # grados por pixel


class LecturaGeoTiffTests(SimpleTestCase):
    """M3: el GeoTIFF se interpreta segun el estandar, no solo en el caso mas simple."""

    def test_amarre_en_un_pixel_distinto_de_la_esquina(self):
        # El pixel (10, 20) esta en (-69.29, -12.80): la esquina queda 10 px al oeste y 20 px al norte.
        archivo = tiff_con_tags({33550: (DOUBLE, (PASO, PASO, 0.0)),
                                 33922: (DOUBLE, (10.0, 20.0, 0.0, -69.29, -12.80, 0.0))})
        lim = limites_geotiff(archivo)
        self.assertAlmostEqual(lim["oeste"], -69.29 - 10 * PASO)
        self.assertAlmostEqual(lim["norte"], -12.80 + 20 * PASO)
        self.assertAlmostEqual(lim["este"], lim["oeste"] + 100 * PASO)
        self.assertAlmostEqual(lim["sur"], lim["norte"] - 50 * PASO)

    def test_pixel_is_point_corre_medio_pixel(self):
        # GTRasterTypeGeoKey (1025) = 2: el amarre es el CENTRO del pixel, no su esquina.
        claves = (1, 1, 0, 1, 1025, 0, 1, 2)
        archivo = tiff_con_tags({33550: (DOUBLE, (PASO, PASO, 0.0)),
                                 33922: (DOUBLE, (0.0, 0.0, 0.0, -69.29, -12.80, 0.0)),
                                 34735: (SHORT, claves)})
        lim = limites_geotiff(archivo)
        self.assertAlmostEqual(lim["oeste"], -69.29 - PASO / 2)
        self.assertAlmostEqual(lim["norte"], -12.80 + PASO / 2)

    def test_matriz_de_transformacion_sin_rotacion(self):
        matriz = (PASO, 0.0, 0.0, -69.29, 0.0, -PASO, 0.0, -12.80, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0)
        lim = limites_geotiff(tiff_con_tags({34264: (DOUBLE, matriz)}))
        self.assertAlmostEqual(lim["oeste"], -69.29)
        self.assertAlmostEqual(lim["sur"], -12.80 - 50 * PASO)

    def test_imagen_rotada_se_rechaza(self):
        # Una imagen girada no cabe en una caja norte/sur/este/oeste: mejor rechazarla que ubicarla mal.
        matriz = (PASO, 0.0002, 0.0, -69.29, 0.0002, -PASO, 0.0, -12.80, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0)
        self.assertIsNone(limites_geotiff(tiff_con_tags({34264: (DOUBLE, matriz)})))
