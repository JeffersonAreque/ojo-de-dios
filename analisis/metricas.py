"""Métricas para evaluar el detector contra una verdad de terreno (docs/METRICAS-DETECTOR.md).

Dos niveles, porque responden preguntas distintas:
- por píxel (precisión, recall, F1, IoU): ¿qué tan bien delimita el área perdida?
- por zona: ¿cuántos cambios reales encuentra y cuántas alertas son falsas? Es lo que
  vive el analista: cada zona falsa es una alerta que revisar.
"""
from dataclasses import dataclass

import cv2
import numpy as np


def _division(a, b):
    return a / b if b else None


@dataclass
class MetricasPixel:
    precision: float | None
    recall: float | None
    f1: float | None
    iou: float | None
    falsos_px: int


@dataclass
class MetricasZona:
    verdaderas: int   # cambios reales en la verdad de terreno
    encontradas: int  # cambios reales tocados por al menos una detección
    detectadas: int   # zonas que marcó el detector
    falsas: int       # zonas detectadas que no tocan ningún cambio real

    @property
    def recall(self):
        return _division(self.encontradas, self.verdaderas)

    @property
    def precision(self):
        return _division(self.detectadas - self.falsas, self.detectadas)


def metricas_pixel(prediccion, verdad):
    prediccion, verdad = prediccion.astype(bool), verdad.astype(bool)
    vp = int((prediccion & verdad).sum())
    fp = int((prediccion & ~verdad).sum())
    fn = int((~prediccion & verdad).sum())
    precision = _division(vp, vp + fp)
    recall = _division(vp, vp + fn)
    f1 = _division(2 * vp, 2 * vp + fp + fn) if verdad.any() else None
    iou = _division(vp, vp + fp + fn) if verdad.any() else None
    return MetricasPixel(precision, recall, f1, iou, fp)


def metricas_zona(prediccion, verdad):
    n_v, etiquetas_v = cv2.connectedComponents(verdad.astype(np.uint8))
    n_p, etiquetas_p = cv2.connectedComponents(prediccion.astype(np.uint8))
    encontradas = len(set(np.unique(etiquetas_v[prediccion.astype(bool)])) - {0})
    acertadas = len(set(np.unique(etiquetas_p[verdad.astype(bool)])) - {0})
    return MetricasZona(verdaderas=n_v - 1, encontradas=encontradas, detectadas=n_p - 1,
                        falsas=(n_p - 1) - acertadas)


def rasterizar(detecciones, limites, forma):
    """Pinta los polígonos (lon, lat) de las detecciones sobre una grilla de `forma` píxeles."""
    alto, ancho = forma
    mascara = np.zeros(forma, np.uint8)
    for d in detecciones:
        puntos = np.array([[(lon - limites.oeste) / (limites.este - limites.oeste) * ancho,
                            (limites.norte - lat) / (limites.norte - limites.sur) * alto]
                           for lon, lat in d.poligono], np.float32)
        cv2.fillPoly(mascara, [np.round(puntos).astype(np.int32)], 1)
    return mascara.astype(bool)
