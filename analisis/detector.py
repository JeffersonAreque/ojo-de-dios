"""Deteccion de cambios en la cobertura vegetal entre dos imagenes RGB.

Metodo (version 1 del piloto):
  1. Se recortan ambas imagenes a la zona geografica que comparten.
  2. Se calcula el indice de verdor ExG (Excess Green) normalizado
     y un umbral automatico (Otsu) para cada fecha:
         ExG = 2g - r - b,  con r, g, b = R/(R+G+B) ...
     La vegetacion tiene ExG alto; suelo desnudo, agua turbia o trochas, bajo.
  3. Pixel con vegetacion antes, sin vegetacion despues Y mas claro que antes = perdida.
     El aclarado separa el suelo expuesto (arena, tierra: mucho mas claro que el dosel) del
     bosque que solo cambio de color en temporada seca (pierde verdor, pero no se aclara).
     Las nubes se enmascaran: lo que no se ve no se cuenta como perdida.
  4. Se limpian los pixeles sueltos (morfologia) y se agrupan en zonas.
  5. Cada zona con area minima se convierte en una deteccion con
     coordenadas, area en m2, tipo de cambio y gravedad.

No es un modelo entrenado: es la linea base contra la que se comparara
el modelo de IA de la fase 2 (segmentacion con imagenes etiquetadas).
"""
from dataclasses import dataclass, field

import cv2
import numpy as np

from concesiones.geo import METROS_POR_GRADO, metros_por_grado_lon

LADO_MAXIMO_PX = 3000
UMBRAL_MIN, UMBRAL_MAX = 0.03, 0.35

# Escalas fisicas del metodo (M2 de la auditoria): estan en metros para que el resultado no
# dependa de la resolucion de la imagen (dron de centimetros, satelite de metros).
# Las imagenes mas finas que RESOLUCION_TRABAJO_M se remuestrean a esa resolucion: para zonas
# de 300 m2 o mas y trochas de 3 a 5 m sobra, y mantiene acotado el costo de la morfologia.
RESOLUCION_TRABAJO_M = 1.0
SUAVIZADO_SIGMA_M = 4.0  # quita la textura de copas y sombras sueltas del indice de verdor
APERTURA_M = 3.0         # borra pixeles sueltos; conserva trochas de 3 m o mas
CIERRE_M = 25.0          # une fragmentos de una misma zona separados por menos de esto
# Perdida = verdor perdido + suelo al menos 30 % mas claro que antes, medido respecto de la
# mediana de cada escena (asi no influyen la exposicion ni la bruma). Medido en la escena de
# prueba: el dosel seco queda en 1,00-1,02; la arena de mineria, en 1,87 o mas.
ACLARADO_MIN = 1.3
# ...o bien, sin verdor despues (N7): rozo, suelo humedo o quema no se aclaran, pero quedan sin
# verde (ExG ~0,02; ceniza ~-0,04). El umbral es RELATIVO a la escena (10 % del verde tipico de su
# vegetacion; ~0,036 en la escena de prueba): en temporada seca todo el dosel pierde verde y un umbral fijo lo
# confundiria con suelo. Se mide en bloques de 15 m, que promedian las copas secas sueltas con su
# entorno. Como es una evidencia mas debil que el aclarado, una zona que solo la tiene debe medir
# al menos 0,5 ha: un claro es una mancha continua; lo que queda del dosel seco son manchas chicas.
SIN_VERDOR_FRACCION = 0.10
SIN_VERDOR_SIGMA_M = 15.0
SIN_VERDOR_AREA_MIN_M2 = 5000
# Nube en color verdadero: muy clara y casi sin color (HSV de 0 a 255). La arena de mineria es
# clara pero con color (saturacion ~64). Se agrega un margen para los bordes difusos.
NUBE_BRILLO_MIN, NUBE_SATURACION_MAX = 210, 30
NUBE_MARGEN_M = 60.0
# Minimos en pixeles: con imagenes gruesas no se puede ir por debajo del ruido de un pixel.
SIGMA_MINIMO_PX, APERTURA_MINIMA_PX, CIERRE_MINIMO_PX = 1.1, 3, 7


@dataclass
class Limites:
    norte: float
    sur: float
    este: float
    oeste: float

    @property
    def ancho_m(self):
        lat_media = (self.norte + self.sur) / 2
        return (self.este - self.oeste) * metros_por_grado_lon(lat_media)

    @property
    def alto_m(self):
        return (self.norte - self.sur) * METROS_POR_GRADO

    def interseccion(self, otro):
        caja = Limites(
            norte=min(self.norte, otro.norte),
            sur=max(self.sur, otro.sur),
            este=min(self.este, otro.este),
            oeste=max(self.oeste, otro.oeste),
        )
        if caja.norte <= caja.sur or caja.este <= caja.oeste:
            return None
        return caja


@dataclass
class Deteccion:
    latitud: float
    longitud: float
    poligono: list
    area_m2: float
    tipo_cambio: str
    gravedad: str


@dataclass
class Resultado:
    cobertura_antes_pct: float
    cobertura_despues_pct: float
    umbral: tuple
    detecciones: list = field(default_factory=list)
    imagen_resultado: np.ndarray = None
    nubes_pct: float = 0.0  # parte de la zona analizada que no se pudo ver

    @property
    def area_perdida_m2(self):
        return round(sum(d.area_m2 for d in self.detecciones), 1)


class ErrorAnalisis(Exception):
    pass


def indice_verdor(img_bgr):
    img = img_bgr.astype(np.float32) + 1.0
    b, g, r = cv2.split(img)
    total = b + g + r
    return (2 * g - r - b) / total


def mascara_nubes(img_bgr):
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    return (hsv[..., 2] >= NUBE_BRILLO_MIN) & (hsv[..., 1] <= NUBE_SATURACION_MAX)


def brillo_relativo(img_bgr, visible):
    """Brillo de cada pixel respecto de la mediana de lo visible (1 = tipico de la escena).

    Solo lo visible: con media escena nublada, la mediana de toda la imagen seria la de la nube
    y el suelo recien expuesto dejaria de parecer mas claro.
    """
    gris = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return gris / max(float(np.median(gris[visible])), 1.0)


def umbral_vegetacion(indice):
    """Umbral de Otsu propio de cada imagen.

    Se calcula por separado para cada fecha porque la bruma, la hora y la
    estacion cambian el color del bosque entre una imagen y otra.
    """
    escalado = np.clip((indice.ravel() + 1) / 3 * 255, 0, 255).astype(np.uint8)
    t, _ = cv2.threshold(escalado, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    umbral = t / 255 * 3 - 1
    # Si casi todo es bosque, Otsu parte el bosque en dos (tonos claros y oscuros).
    # Por eso el umbral nunca supera el 60 % del verdor tipico (mediana) de la imagen.
    umbral = min(umbral, 0.6 * float(np.median(indice)))
    return float(np.clip(umbral, UMBRAL_MIN, UMBRAL_MAX))


def recortar(img, lim, caja):
    alto, ancho = img.shape[:2]
    x0 = round((caja.oeste - lim.oeste) / (lim.este - lim.oeste) * ancho)
    x1 = round((caja.este - lim.oeste) / (lim.este - lim.oeste) * ancho)
    y0 = round((lim.norte - caja.norte) / (lim.norte - lim.sur) * alto)
    y1 = round((lim.norte - caja.sur) / (lim.norte - lim.sur) * alto)
    return img[y0:y1, x0:x1]


def nucleo_px(metros, m_por_px, minimo_px):
    """Lado impar en pixeles de un elemento de `metros`, nunca menor que `minimo_px`."""
    lado = max(minimo_px, round(metros / m_por_px))
    return lado if lado % 2 else lado + 1


def a_resolucion_de_trabajo(img, m_por_px):
    """Remuestrea a RESOLUCION_TRABAJO_M si la imagen es mas fina. Devuelve (imagen, m/px)."""
    if m_por_px >= RESOLUCION_TRABAJO_M:
        return img, m_por_px
    factor = m_por_px / RESOLUCION_TRABAJO_M
    return cv2.resize(img, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA), RESOLUCION_TRABAJO_M


def reducir(img):
    lado = max(img.shape[:2])
    if lado <= LADO_MAXIMO_PX:
        return img
    factor = LADO_MAXIMO_PX / lado
    return cv2.resize(img, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)


def clasificar(contorno, area_m2):
    (_, _), (w, h), _ = cv2.minAreaRect(contorno)
    alargamiento = max(w, h) / max(min(w, h), 1)
    if alargamiento >= 4:
        tipo = "trocha"
    elif area_m2 >= 10_000:
        tipo = "perdida"
    else:
        tipo = "claro"

    if area_m2 >= 5000:
        gravedad = "alta"
    elif area_m2 >= 1000 or tipo == "trocha":
        gravedad = "media"
    else:
        gravedad = "baja"
    return tipo, gravedad


def recuadro_px(caja, zona, ancho, alto):
    """Convierte una zona geografica en (x0, y0, x1, y1) dentro de la imagen recortada."""
    x0 = max(0, int((zona.oeste - caja.oeste) / (caja.este - caja.oeste) * ancho))
    x1 = min(ancho, int(round((zona.este - caja.oeste) / (caja.este - caja.oeste) * ancho)))
    y0 = max(0, int((caja.norte - zona.norte) / (caja.norte - caja.sur) * alto))
    y1 = min(alto, int(round((caja.norte - zona.sur) / (caja.norte - caja.sur) * alto)))
    return x0, y0, x1, y1


def comparar(img_antes, lim_antes, img_despues, lim_despues, area_minima_m2=300, zona=None):
    """Compara dos imagenes. Si se indica `zona` (la concesion mas su perimetro),
    los umbrales se calculan con toda la imagen pero solo se buscan cambios en esa zona."""
    caja = lim_antes.interseccion(lim_despues)
    if caja is None:
        raise ErrorAnalisis("Las dos imágenes no cubren una zona en común.")

    antes = reducir(recortar(img_antes, lim_antes, caja))
    despues = recortar(img_despues, lim_despues, caja)
    if antes.size == 0 or despues.size == 0:
        raise ErrorAnalisis("La zona en común es demasiado pequeña.")
    antes, _ = a_resolucion_de_trabajo(antes, min(caja.ancho_m / antes.shape[1], caja.alto_m / antes.shape[0]))
    despues = cv2.resize(despues, (antes.shape[1], antes.shape[0]), interpolation=cv2.INTER_AREA)

    alto, ancho = antes.shape[:2]
    m_por_px_x = caja.ancho_m / ancho
    m_por_px_y = caja.alto_m / alto
    area_px_m2 = m_por_px_x * m_por_px_y
    m_por_px = (m_por_px_x + m_por_px_y) / 2

    sigma = max(SIGMA_MINIMO_PX, SUAVIZADO_SIGMA_M / m_por_px)
    margen = nucleo_px(2 * NUBE_MARGEN_M, m_por_px, 3)
    nubes = cv2.dilate((mascara_nubes(antes) | mascara_nubes(despues)).astype(np.uint8),
                       cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (margen, margen))).astype(bool)
    # Negro puro = sin datos (bordes que deja la reproyeccion de un GeoTIFF): tampoco se ve.
    sin_datos = (antes.max(axis=2) == 0) | (despues.max(axis=2) == 0)
    visible = ~nubes & ~sin_datos

    exg_antes = cv2.GaussianBlur(indice_verdor(antes), (0, 0), sigma)
    exg_despues = cv2.GaussianBlur(indice_verdor(despues), (0, 0), sigma)
    if not visible.any():
        raise ErrorAnalisis("Las nubes cubren toda la zona en común.")
    # El umbral se calcula solo con lo visible: una nube grande no debe arrastrar a Otsu.
    umbral_antes = umbral_vegetacion(exg_antes[visible])
    umbral_despues = umbral_vegetacion(exg_despues[visible])
    veg_antes = exg_antes > umbral_antes
    veg_despues = exg_despues > umbral_despues
    aclarado = (cv2.GaussianBlur(brillo_relativo(despues, visible), (0, 0), sigma)
                / np.maximum(cv2.GaussianBlur(brillo_relativo(antes, visible), (0, 0), sigma), 1e-3))
    sigma_bloque = max(SIGMA_MINIMO_PX, SIN_VERDOR_SIGMA_M / m_por_px)
    exg_bloque = cv2.GaussianBlur(indice_verdor(despues), (0, 0), sigma_bloque)
    referencia = veg_antes & visible
    verde_tipico = float(np.median(exg_bloque[referencia])) if referencia.any() else 0.0
    sin_verdor = exg_bloque < SIN_VERDOR_FRACCION * max(verde_tipico, 0.0)

    if zona is not None:
        if caja.interseccion(zona) is None:
            raise ErrorAnalisis("Las imágenes no cubren la concesión.")
        x0, y0, x1, y1 = recuadro_px(caja, zona, ancho, alto)
    else:
        x0, y0, x1, y1 = 0, 0, ancho, alto
    dentro = np.zeros((alto, ancho), bool)
    dentro[y0:y1, x0:x1] = True

    suelo_expuesto = (aclarado >= ACLARADO_MIN) | sin_verdor
    perdida = (veg_antes & ~veg_despues & suelo_expuesto & visible & dentro).astype(np.uint8) * 255
    # apertura pequena para no borrar trochas delgadas; cierre mayor para unir fragmentos
    apertura = nucleo_px(APERTURA_M, m_por_px, APERTURA_MINIMA_PX)
    cierre = nucleo_px(CIERRE_M, m_por_px, CIERRE_MINIMO_PX)
    perdida = cv2.morphologyEx(perdida, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (apertura, apertura)))
    perdida = cv2.morphologyEx(perdida, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (cierre, cierre)))

    contornos, _ = cv2.findContours(perdida, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    def a_geo(x, y):
        lon = caja.oeste + (x / ancho) * (caja.este - caja.oeste)
        lat = caja.norte - (y / alto) * (caja.norte - caja.sur)
        return round(lat, 6), round(lon, 6)

    detecciones, validos = [], []
    for c in contornos:
        area_m2 = cv2.contourArea(c) * area_px_m2
        if area_m2 < area_minima_m2:
            continue
        bx, by, bw, bh = cv2.boundingRect(c)
        mascara = np.zeros((bh, bw), np.uint8)
        cv2.drawContours(mascara, [c - (bx, by)], -1, 1, thickness=cv2.FILLED)
        solo_sin_verdor = aclarado[by:by + bh, bx:bx + bw][mascara.astype(bool)].mean() < ACLARADO_MIN
        if solo_sin_verdor and area_m2 < SIN_VERDOR_AREA_MIN_M2:
            continue
        m = cv2.moments(c)
        lat, lon = a_geo(m["m10"] / m["m00"], m["m01"] / m["m00"])
        simple = cv2.approxPolyDP(c, 1.5, True).reshape(-1, 2)
        poligono = [[lon_v, lat_v] for lat_v, lon_v in (a_geo(x, y) for x, y in simple)]
        tipo, gravedad = clasificar(c, area_m2)
        detecciones.append(Deteccion(lat, lon, poligono, round(area_m2, 1), tipo, gravedad))
        validos.append(c)

    detecciones.sort(key=lambda d: d.area_m2, reverse=True)

    marcada = despues.copy()
    capa = marcada.copy()
    capa[nubes & dentro] = (230, 200, 120)  # celeste: zona que no se pudo ver
    cv2.drawContours(capa, validos, -1, (0, 0, 255), thickness=cv2.FILLED)
    marcada = cv2.addWeighted(capa, 0.35, marcada, 0.65, 0)
    cv2.drawContours(marcada, validos, -1, (0, 0, 255), thickness=2)
    if zona is not None:
        cv2.rectangle(marcada, (x0, y0), (x1 - 1, y1 - 1), (0, 255, 255), 2)

    vista = dentro & visible
    if not vista.any():
        raise ErrorAnalisis("Las nubes cubren toda la concesión.")
    return Resultado(
        cobertura_antes_pct=round(float(veg_antes[vista].mean()) * 100, 2),
        cobertura_despues_pct=round(float(veg_despues[vista].mean()) * 100, 2),
        umbral=(round(umbral_antes, 3), round(umbral_despues, 3)),
        detecciones=detecciones,
        imagen_resultado=marcada,
        nubes_pct=round(float(nubes[dentro].mean()) * 100, 1),
    )
