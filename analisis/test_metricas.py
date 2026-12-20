"""Pruebas de las métricas de evaluación del detector (docs/METRICAS-DETECTOR.md)."""
import numpy as np
from django.test import SimpleTestCase

from .detector import Deteccion, Limites
from .metricas import metricas_pixel, metricas_zona, rasterizar

LIM = Limites(norte=-12.0, sur=-12.1, este=-69.0, oeste=-69.1)


def cuadro(x0, y0, x1, y1, forma=(100, 100)):
    m = np.zeros(forma, bool)
    m[y0:y1, x0:x1] = True
    return m


class MetricasPixelTests(SimpleTestCase):
    def test_prediccion_perfecta(self):
        v = cuadro(10, 10, 20, 20)
        m = metricas_pixel(v, v)
        self.assertEqual((m.precision, m.recall, m.f1, m.iou), (1.0, 1.0, 1.0, 1.0))

    def test_mitad_de_la_zona_y_nada_de_mas(self):
        verdad, pred = cuadro(0, 0, 10, 10), cuadro(0, 0, 10, 5)
        m = metricas_pixel(pred, verdad)
        self.assertEqual(m.precision, 1.0)
        self.assertEqual(m.recall, 0.5)
        self.assertAlmostEqual(m.f1, 2 / 3)
        self.assertEqual(m.iou, 0.5)

    def test_sin_cambios_reales_ni_detecciones_no_hay_division_por_cero(self):
        vacio = np.zeros((10, 10), bool)
        m = metricas_pixel(vacio, vacio)
        self.assertIsNone(m.precision)
        self.assertIsNone(m.recall)
        self.assertEqual(m.falsos_px, 0)

    def test_falsas_alarmas_sin_cambios_reales(self):
        m = metricas_pixel(cuadro(0, 0, 4, 5), np.zeros((100, 100), bool))
        self.assertEqual(m.precision, 0.0)
        self.assertIsNone(m.recall)
        self.assertEqual(m.falsos_px, 20)


class MetricasZonaTests(SimpleTestCase):
    def test_cuenta_zonas_encontradas_y_falsas(self):
        verdad = cuadro(0, 0, 10, 10) | cuadro(50, 50, 60, 60) | cuadro(80, 0, 90, 10)  # 3 cambios
        pred = cuadro(2, 2, 8, 8) | cuadro(52, 52, 55, 55) | cuadro(30, 80, 35, 85)    # 2 aciertos, 1 falsa
        m = metricas_zona(pred, verdad)
        self.assertEqual((m.verdaderas, m.encontradas, m.detectadas, m.falsas), (3, 2, 3, 1))
        self.assertAlmostEqual(m.recall, 2 / 3)
        self.assertAlmostEqual(m.precision, 2 / 3)


class RasterizarTests(SimpleTestCase):
    def test_un_poligono_vuelve_a_los_pixeles_correctos(self):
        # cuadrado de 0,02 grados en la esquina noroeste: 20 x 20 px de una imagen de 100 x 100
        poligono = [[-69.1, -12.0], [-69.08, -12.0], [-69.08, -12.02], [-69.1, -12.02]]
        d = Deteccion(-12.01, -69.09, poligono, 1.0, "claro", "baja")
        m = rasterizar([d], LIM, (100, 100))
        self.assertTrue(m[5, 5])
        self.assertFalse(m[50, 50])
        self.assertAlmostEqual(m.sum(), 20 * 20, delta=45)
