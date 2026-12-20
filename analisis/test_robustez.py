"""Robustez del detector ante lo que pasa con imágenes reales (auditoría, sección 4).

Cada escenario parte del par sintético de analisis/sintetico.py: 900 x 900 px sobre ~3,3 km,
unos 3,6 m por píxel, con tres cambios reales (dos claros de minería y una trocha).

Nubes y temporada seca se corrigieron en la etapa 3b: máscara de nubes y regla de pérdida
de verdor CON aclarado del suelo. Ver docs/ROBUSTEZ.md.
"""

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

    # ---------------------------------------------------------------- nubes y temporada (etapa 3b)

    @staticmethod
    def con_nube(img, centro, radio):
        nube = img.copy()
        cv2.circle(nube, centro, radio, (235, 235, 235), -1)
        return cv2.GaussianBlur(nube, (31, 31), 0)

    @staticmethod
    def secar(img):
        seco = img.astype(np.int16)
        seco[..., 2] += 35
        seco[..., 1] -= 10
        return np.clip(seco, 0, 255).astype(np.uint8)

    def test_una_nube_no_se_confunde_con_deforestacion(self):
        r = self.detectar(self.con_nube(self.antes, (450, 300), 70))
        self.assertSinFalsasAlarmas(r)
        # Y se informa cuánto de la zona no se pudo ver: ~1,5 % (círculo de r=70 px en 900 x 900).
        self.assertGreater(r.nubes_pct, 1.0)

    def test_sin_nubes_no_se_informa_cobertura_nubosa(self):
        self.assertEqual(self.referencia.nubes_pct, 0)

    def test_con_media_escena_nublada_se_detecta_lo_visible(self):
        # La mitad superior tapada; la trocha (abajo) sigue a la vista y debe detectarse.
        nublada = self.despues.copy()
        nublada[:450, :] = (235, 235, 235)
        r = self.detectar(nublada)
        self.assertIn("trocha", {d.tipo_cambio for d in r.detecciones})
        self.assertGreater(r.nubes_pct, 45)

    def test_una_nube_grande_no_altera_el_umbral_de_la_imagen(self):
        nublada = self.despues.copy()
        nublada[:450, :] = (235, 235, 235)
        self.assertAlmostEqual(self.detectar(nublada).umbral[1], self.referencia.umbral[1], delta=0.03)

    def test_los_pixeles_sin_datos_no_cuentan(self):
        # Al reproyectar un GeoTIFF real quedan bordes negros (sin datos): no son "suelo sin bosque".
        # Medido en un par Sentinel-2 de La Pampa: el 19,7 % de la imagen era borde sin datos.
        recortada = self.antes.copy()
        recortada[:, 700:] = 0
        r = self.detectar(recortada)
        self.assertSinFalsasAlarmas(r)
        self.assertAlmostEqual(r.cobertura_despues_pct, r.cobertura_antes_pct, delta=2)

    def test_el_dosel_seco_no_se_confunde_con_deforestacion(self):
        self.assertSinFalsasAlarmas(self.detectar(self.secar(self.antes)))

    def test_en_temporada_seca_los_cambios_reales_se_siguen_detectando(self):
        r = self.detectar(self.secar(self.despues))
        self.assertEqual(sorted(d.tipo_cambio for d in r.detecciones), ["perdida", "perdida", "trocha"])

    def claro(self, color):
        """Un claro de ~3,8 ha con el suelo del color dado (BGR), en el mismo lugar que el de la referencia."""
        despues = self.antes.copy()
        cv2.ellipse(despues, (int(900 * 0.62), int(900 * 0.55)), (63, 45), 20, 0, 360, color, -1)
        return self.detectar(despues)

    # N7: claros que NO se aclaran. Sin verdor después, son pérdida aunque el suelo quede oscuro.
    def test_un_claro_de_suelo_oscuro_se_detecta(self):
        r = self.claro((75, 95, 110))  # rozo o suelo húmedo, ~1,2 veces el brillo del bosque
        self.assertEqual(len(r.detecciones), 1)
        self.assertGreater(r.area_perdida_m2, 3 * HA)

    def test_un_claro_mas_oscuro_que_el_bosque_se_detecta(self):
        r = self.claro((60, 75, 85))  # suelo húmedo o recién quemado, más oscuro que el bosque
        self.assertEqual(len(r.detecciones), 1)
        self.assertGreater(r.area_perdida_m2, 3 * HA)

    def test_una_quema_con_ceniza_se_detecta(self):
        r = self.claro((40, 40, 45))  # ceniza gris oscura
        self.assertEqual(len(r.detecciones), 1)
        self.assertGreater(r.area_perdida_m2, 3 * HA)

    def test_un_claro_chico_de_arena_se_sigue_detectando(self):
        # El área mínima de 0,5 ha es solo para la evidencia "sin verdor": un claro chico que SÍ se
        # aclaró (arena de minería) se sigue detectando desde 300 m2, como antes de N7.
        despues = self.antes.copy()
        cv2.ellipse(despues, (300, 620), (9, 7), 0, 0, 360, (150, 180, 200), -1)  # ~0,27 ha
        r = self.detectar(despues)
        self.assertEqual(len(r.detecciones), 1)
        self.assertLess(r.area_perdida_m2, 0.5 * HA)

    def test_el_dosel_seco_desenfocado_no_se_confunde_con_deforestacion(self):
        # Lo más parecido a "sin verdor" que no es pérdida: copas secas y una imagen más borrosa.
        self.assertSinFalsasAlarmas(self.detectar(cv2.GaussianBlur(self.secar(self.antes), (9, 9), 0)))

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
