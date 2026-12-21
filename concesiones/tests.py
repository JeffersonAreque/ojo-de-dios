import shutil
import tempfile
from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings

from alertas.models import Alerta
from analisis.models import Analisis
from cuentas.models import Usuario
from vuelos.models import Imagen

from .models import Concesion, Concesionaria

MEDIA_TEMPORAL = tempfile.mkdtemp()

# Límites del recorte real (concesiones/demo_sentinel2/LEEME.md)
OESTE, ESTE, NORTE, SUR = -69.9152, -69.8648, -12.9698, -13.0201


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class DemoConImagenesRealesTests(TestCase):
    """La demo de la exposición: 4 actores ficticios e imágenes reales de Sentinel-2."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)

    def test_por_defecto_deja_la_base_lista_para_la_demo_en_vivo(self):
        # El administrador crea la concesión y el técnico sube los vuelos durante la demo.
        call_command("cargar_demo", stdout=StringIO())
        self.assertEqual(set(Usuario.objects.values_list("username", flat=True)),
                         {"admin", "analista", "tecnico", "cliente"})
        self.assertFalse(Concesion.objects.exists())
        self.assertFalse(Imagen.objects.exists())

    def test_la_empresa_y_el_cliente_son_claramente_ficticios(self):
        call_command("cargar_demo", stdout=StringIO())
        empresa = Concesionaria.objects.get()
        self.assertIn("ficticia", empresa.razon_social)
        self.assertEqual(Usuario.objects.get(username="cliente").concesionaria, empresa)

    def test_completa_carga_la_zona_real_con_tres_vuelos_georreferenciados(self):
        call_command("cargar_demo", "--completa", stdout=StringIO())
        concesion = Concesion.objects.get()
        self.assertEqual(concesion.nombre, "Zona de estudio (imágenes reales Sentinel-2)")
        imagenes = list(Imagen.objects.order_by("vuelo__fecha_vuelo"))
        self.assertEqual([i.vuelo.fecha_vuelo.year for i in imagenes], [2022, 2023, 2024])
        for imagen in imagenes:
            with self.subTest(imagen.vuelo.fecha_vuelo):
                self.assertEqual(imagen.fuente, Imagen.Fuente.SATELITE)
                self.assertTrue(imagen.archivo.name.endswith(".png"))  # el navegador no muestra GeoTIFF
                self.assertAlmostEqual(imagen.oeste, OESTE, places=3)
                self.assertAlmostEqual(imagen.este, ESTE, places=3)
                self.assertAlmostEqual(imagen.norte, NORTE, places=3)
                self.assertAlmostEqual(imagen.sur, SUR, places=3)
                self.assertAlmostEqual(imagen.resolucion_m, 10, delta=1)
        # la concesión queda dentro de las imágenes, para que el análisis la cubra entera
        caja = concesion.caja
        self.assertTrue(OESTE < caja["oeste"] < caja["este"] < ESTE and SUR < caja["sur"] < caja["norte"] < NORTE)

    def test_analizar_compara_2022_con_2023_y_encuentra_perdida_real(self):
        call_command("cargar_demo", "--analizar", stdout=StringIO())
        analisis = Analisis.objects.get()
        self.assertEqual((analisis.imagen_antes.vuelo.fecha_vuelo.year, analisis.imagen_despues.vuelo.fecha_vuelo.year),
                         (2022, 2023))
        self.assertGreater(analisis.alertas.count(), 10)
        self.assertGreater(analisis.area_perdida_ha, 30)
        self.assertLess(analisis.cobertura_despues_pct, analisis.cobertura_antes_pct)
        self.assertFalse(analisis.alertas.exclude(estado=Alerta.Estado.PENDIENTE).exists())

    def test_es_repetible(self):
        call_command("cargar_demo", "--completa", stdout=StringIO())
        call_command("cargar_demo", "--completa", stdout=StringIO())
        self.assertEqual(Concesion.objects.count(), 1)
        self.assertEqual(Imagen.objects.count(), 3)
