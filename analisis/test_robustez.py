"""Robustez del detector ante lo que pasa con imágenes reales (auditoría, sección 4).

Cada escenario parte del par sintético de analisis/sintetico.py: 900 x 900 px sobre ~3,3 km,
unos 3,6 m por píxel, con tres cambios reales (dos claros de minería y una trocha).

Los escenarios marcados con expectedFailure son limitaciones CONOCIDAS del método ExG + Otsu
que la etapa 3b debe corregir. Cuando se corrijan, la prueba pasará, unittest la informará
como "unexpected success" y habrá que quitar la marca: la suite no deja olvidar el arreglo.
"""
import unittest

import cv2
import numpy as np
from django.test import SimpleTestCase

from .detector import Limites, comparar
from .sintetico import generar_par

LIM = Limites(norte=-12.800, sur=-12.830, este=-69.270, oeste=-69.300)
HA = 10_000


class EscenariosDeRobustezTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.antes, cls.despues = generar_par()
        cls.referencia = comparar(cls.antes, LIM, cls.despues, LIM)

    def detectar(self, despues, antes=None):
        return comparar(self.antes if antes is None else antes, LIM, despues, LIM)

    def assertSinFalsasAlarmas(self, resultado):
        self.assertEqual(len(resultado.detecciones), 0,
                         f"{len(resultado.detecciones)} zonas falsas, {resultado.area_perdida_m2 / HA:.2f} ha")

    # ---------------------------------------------------------------- lo que ya resiste

    def test_referencia_encuentra_los_tres_cambios_reales(self):
        tipos = sorted(d.tipo_cambio for d in self.referencia.detecciones)
        self.assertEqual(tipos, ["perdida", "perdida", "trocha"])
        self.assertAlmostEqual(self.referencia.area_perdida_m2 / HA, 16.7, delta=1.5)

    def test_sin_cambios_no_hay_alertas(self):
        self.assertSinFalsasAlarmas(self.detectar(self.antes.copy()))

    def test_desalineacion_de_un_pixel_no_genera_alertas(self):
        # Garantía actual: hasta ~4 m de error de georreferencia, sin falsas alarmas.
        # Con 2 px (~7 m) ya aparecen bordes falsos: ver docs/ROBUSTEZ.md.
        movida = cv2.warpAffine(self.antes, np.float32([[1, 0, 1], [0, 1, 1]]), (900, 900),
                                borderMode=cv2.BORDER_REFLECT)
        self.assertSinFalsasAlarmas(self.detectar(movida))

    def test_sombra_de_nube_no_genera_alertas(self):
        sombra = self.antes.copy()
        mascara = np.zeros(sombra.shape[:2], np.uint8)
        cv2.circle(mascara, (600, 250), 80, 255, -1)
        sombra[mascara > 0] = (sombra[mascara > 0] * 0.35).astype(np.uint8)
        self.assertSinFalsasAlarmas(self.detectar(sombra))

    def test_escena_mas_oscura_no_genera_alertas(self):
        self.assertSinFalsasAlarmas(self.detectar((self.antes * 0.5).astype(np.uint8)))

    def test_bruma_no_genera_alertas(self):
        bruma = cv2.addWeighted(self.antes, 0.6, np.full_like(self.antes, 200), 0.4, 0)
        self.assertSinFalsasAlarmas(self.detectar(bruma))

    # ---------------------------------------------------------------- limitaciones conocidas (etapa 3b)

    @unittest.expectedFailure
    def test_una_nube_no_se_confunde_con_deforestacion(self):
        nube = self.antes.copy()
        cv2.circle(nube, (450, 300), 70, (235, 235, 235), -1)
        self.assertSinFalsasAlarmas(self.detectar(cv2.GaussianBlur(nube, (31, 31), 0)))

    @unittest.expectedFailure
    def test_el_dosel_seco_no_se_confunde_con_deforestacion(self):
        seco = self.antes.astype(np.int16)
        seco[..., 2] += 35
        seco[..., 1] -= 10
        self.assertSinFalsasAlarmas(self.detectar(np.clip(seco, 0, 255).astype(np.uint8)))

    @unittest.expectedFailure
    def test_una_nube_sobre_un_cambio_no_infla_el_area(self):
        tapada = self.despues.copy()
        cv2.circle(tapada, (int(900 * 0.62), int(900 * 0.55)), 90, (235, 235, 235), -1)
        self.assertLessEqual(self.detectar(tapada).area_perdida_m2, self.referencia.area_perdida_m2)


class InvarianciaDeEscalaTests(SimpleTestCase):
    """M2: la misma escena con más detalle debe dar las mismas zonas, no más fragmentos."""

    def test_triple_de_resolucion_da_las_mismas_zonas(self):
        antes, despues = generar_par()
        base = comparar(antes, LIM, despues, LIM)
        def ampliar(img):
            return cv2.resize(img, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)

        fina = comparar(ampliar(antes), LIM, ampliar(despues), LIM)
        self.assertEqual(sorted(d.tipo_cambio for d in fina.detecciones),
                         sorted(d.tipo_cambio for d in base.detecciones))
        self.assertAlmostEqual(fina.area_perdida_m2, base.area_perdida_m2, delta=0.1 * base.area_perdida_m2)

    def test_una_imagen_de_dron_se_analiza_a_la_resolucion_de_trabajo(self):
        # La misma escena sobre ~500 m: a 0,55 m/px (dron) y a ~1 m/px deben dar lo mismo.
        pequena = Limites(norte=-12.800, sur=-12.8045, este=-69.2954, oeste=-69.300)
        antes, despues = generar_par()

        def a_un_metro(img):
            return cv2.resize(img, (500, 500), interpolation=cv2.INTER_AREA)

        dron = comparar(antes, pequena, despues, pequena)
        metro = comparar(a_un_metro(antes), pequena, a_un_metro(despues), pequena)
        self.assertEqual(dron.imagen_resultado.shape[:2], metro.imagen_resultado.shape[:2])
        self.assertEqual(len(dron.detecciones), len(metro.detecciones))
        self.assertAlmostEqual(dron.area_perdida_m2, metro.area_perdida_m2, delta=0.05 * metro.area_perdida_m2)
