"""Lectura de la georreferenciacion de un GeoTIFF y conversion a PNG.

Se aceptan GeoTIFF en grados (WGS84) sin rotacion, de dos formas estandar:
  - ModelTiepointTag (un pixel (I, J) amarrado a una coordenada (X, Y)) + ModelPixelScaleTag;
  - ModelTransformationTag (matriz afin), si no tiene terminos de rotacion.
Si GTRasterTypeGeoKey indica PixelIsPoint, el amarre es el CENTRO del pixel y la esquina
queda medio pixel mas al noroeste. Una imagen rotada no cabe en una caja norte/sur/este/oeste:
se rechaza en lugar de ubicarla mal. Los navegadores no muestran TIFF: se guarda como PNG.
"""
import io

from django.core.files.base import ContentFile
from PIL import Image

TAG_ESCALA = 33550
TAG_PUNTO_AMARRE = 33922
TAG_TRANSFORMACION = 34264
TAG_CLAVES_GEO = 34735
CLAVE_TIPO_RASTER, PIXEL_IS_POINT = 1025, 2


def _tipo_raster(claves):
    """Valor de GTRasterTypeGeoKey en el GeoKeyDirectoryTag (1 = PixelIsArea por defecto)."""
    claves = list(claves or [])
    for i in range(4, len(claves) - 3, 4):
        if claves[i] == CLAVE_TIPO_RASTER and claves[i + 1] == 0:
            return claves[i + 3]
    return 1


def _esquina_y_paso(tags):
    """(oeste, norte, paso_x, paso_y) del borde superior izquierdo, o None."""
    matriz = tags.get(TAG_TRANSFORMACION)
    if matriz:
        if matriz[1] or matriz[4]:
            return None  # imagen rotada
        return float(matriz[3]), float(matriz[7]), float(matriz[0]), -float(matriz[5])
    escala, amarre = tags.get(TAG_ESCALA), tags.get(TAG_PUNTO_AMARRE)
    if not escala or not amarre:
        return None
    paso_x, paso_y = float(escala[0]), float(escala[1])
    i, j, x, y = (float(v) for v in (amarre[0], amarre[1], amarre[3], amarre[4]))
    return x - i * paso_x, y + j * paso_y, paso_x, paso_y


def limites_geotiff(archivo):
    """Devuelve dict con norte/sur/este/oeste o None si no es un GeoTIFF util."""
    try:
        archivo.seek(0)
        with Image.open(archivo) as img:
            if img.format != "TIFF":
                return None
            tags = img.tag_v2
            georef = _esquina_y_paso(tags)
            if georef is None:
                return None
            oeste, norte, paso_x, paso_y = georef
            if _tipo_raster(tags.get(TAG_CLAVES_GEO)) == PIXEL_IS_POINT:
                oeste, norte = oeste - paso_x / 2, norte + paso_y / 2
            ancho, alto = img.size
            este = oeste + paso_x * ancho
            sur = norte - paso_y * alto
    except Exception:
        return None
    finally:
        archivo.seek(0)
    # si los valores no parecen grados, el TIFF esta en metros (UTM) y no se usa
    if not (-90 <= sur < norte <= 90 and -180 <= oeste < este <= 180):
        return None
    return {"norte": norte, "sur": sur, "este": este, "oeste": oeste}


def convertir_a_png(archivo):
    archivo.seek(0)
    with Image.open(archivo) as img:
        salida = io.BytesIO()
        img.convert("RGB").save(salida, format="PNG")
    nombre = archivo.name.rsplit(".", 1)[0] + ".png"
    return ContentFile(salida.getvalue(), name=nombre)
