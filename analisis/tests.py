import shutil
import tempfile
from datetime import date

import cv2
from django.core.files.base import ContentFile
from django.test import SimpleTestCase, TestCase, override_settings

from concesiones.geo import area_poligono_ha, punto_en_poligono
from concesiones.models import Concesion, Concesionaria
from cuentas.models import Usuario
from vuelos.models import Imagen, Vuelo

from .detector import ErrorAnalisis, Limites, comparar
from .servicio import ejecutar_analisis
from .sintetico import generar_par

LIM = Limites(norte=-12.800, sur=-12.830, este=-69.270, oeste=-69.300)


class DetectorTests(SimpleTestCase):
    def test_detecta_los_claros_y_la_trocha_nuevos(self):
        antes, despues = generar_par()
        r = comparar(antes, LIM, despues, LIM)
        self.assertEqual(len(r.detecciones), 3)
        self.assertIn("trocha", {d.tipo_cambio for d in r.detecciones})
        self.assertLess(r.cobertura_despues_pct, r.cobertura_antes_pct)

    def test_sin_cambios_no_genera_detecciones(self):
        antes, _ = generar_par()
        r = comparar(antes, LIM, antes.copy(), LIM)
        self.assertEqual(r.detecciones, [])

    def test_coordenadas_dentro_de_la_imagen(self):
        antes, despues = generar_par()
        for d in comparar(antes, LIM, despues, LIM).detecciones:
            self.assertTrue(LIM.sur <= d.latitud <= LIM.norte)
            self.assertTrue(LIM.oeste <= d.longitud <= LIM.este)

    def test_imagenes_sin_zona_comun(self):
        antes, despues = generar_par(200, 200)
        lejos = Limites(norte=-11.0, sur=-11.1, este=-70.0, oeste=-70.1)
        with self.assertRaises(ErrorAnalisis):
            comparar(antes, LIM, despues, lejos)


class TemporadaTests(SimpleTestCase):
    """En Madre de Dios la temporada seca va de mayo a octubre; la de lluvias, de noviembre a abril."""

    def test_fechas_de_la_misma_temporada(self):
        from .servicio import aviso_de_temporada
        self.assertIsNone(aviso_de_temporada(date(2026, 8, 1), date(2026, 10, 20)))
        self.assertIsNone(aviso_de_temporada(date(2025, 12, 1), date(2026, 3, 15)))

    def test_fechas_de_temporadas_distintas(self):
        from .servicio import aviso_de_temporada
        aviso = aviso_de_temporada(date(2026, 3, 10), date(2026, 8, 5))
        self.assertIn("temporadas distintas", aviso)
        self.assertIn("lluvias", aviso)
        self.assertIn("seca", aviso)


class GeoTests(SimpleTestCase):
    cuadrado = [[-69.30, -12.80], [-69.29, -12.80], [-69.29, -12.81], [-69.30, -12.81]]

    def test_area_aproximada(self):
        # ~1.085 km x 1.113 km ≈ 120.8 ha
        self.assertAlmostEqual(area_poligono_ha(self.cuadrado), 120.8, delta=1.5)

    def test_punto_en_poligono(self):
        self.assertTrue(punto_en_poligono(-69.295, -12.805, self.cuadrado))
        self.assertFalse(punto_en_poligono(-69.28, -12.805, self.cuadrado))


MEDIA_TEMPORAL = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL)
class MensajeDelAnalisisTests(TestCase):
    """El analista ve en el resultado todo lo que limita la comparación."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)

    def test_avisa_temporadas_distintas_y_nubes(self):
        tecnico = Usuario.objects.create_user("t", password="x", rol=Usuario.Rol.TECNICO)
        analista = Usuario.objects.create_user("a", password="x", rol=Usuario.Rol.ANALISTA)
        empresa = Concesionaria.objects.create(ruc="20100000001", razon_social="Empresa")
        concesion = Concesion.objects.create(
            concesionaria=empresa, nombre="Concesión", codigo_contrato="C-1",
            limite=[[-69.295, -12.805], [-69.275, -12.805], [-69.275, -12.825], [-69.295, -12.825]])
        antes, despues = generar_par()
        cv2.circle(despues, (200, 200), 70, (235, 235, 235), -1)  # nube
        imagenes = []
        for fecha, img in [(date(2026, 3, 1), antes), (date(2026, 8, 1), despues)]:
            vuelo = Vuelo.objects.create(concesion=concesion, operador=tecnico, fecha_vuelo=fecha)
            imagen = Imagen(vuelo=vuelo, ancho_px=900, alto_px=900,
                            norte=LIM.norte, sur=LIM.sur, este=LIM.este, oeste=LIM.oeste)
            imagen.archivo.save("i.png", ContentFile(cv2.imencode(".png", img)[1].tobytes()), save=True)
            imagenes.append(imagen)
        analisis = ejecutar_analisis(concesion, imagenes[0], imagenes[1], analista)
        self.assertIn("temporadas distintas", analisis.mensaje)
        self.assertIn("nubes", analisis.mensaje)
