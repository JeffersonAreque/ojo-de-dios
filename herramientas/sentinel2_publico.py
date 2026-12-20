"""Prueba del detector con un par real de Sentinel-2 L2A (docs/ROBUSTEZ.md, etapa 3b).

Descarga sin registro desde AWS Open Data (catalogo publico Earth Search), recorta ~4 km
alrededor de La Pampa (Madre de Dios), reproyecta a WGS84 como GeoTIFF y lo analiza con el
mismo codigo de la app (vuelos/georef.py y analisis/detector.py).

Requiere rasterio, que NO es dependencia de la app:  pip install rasterio
Uso (desde la raiz del repositorio):
    python herramientas/sentinel2_publico.py S2A_19LDF_20220824_0_L2A S2A_19LDF_20240813_0_L2A
Los archivos quedan en herramientas/datos/ (ignorada por git).

Contiene datos Copernicus Sentinel modificados.
"""
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import rasterio
from PIL import Image
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds
from rasterio.windows import from_bounds

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from analisis.detector import Limites, comparar  # noqa: E402
from vuelos.georef import limites_geotiff  # noqa: E402

BBOX = (-69.93, -12.99, -69.89, -12.95)  # oeste, sur, este, norte
CARPETA = Path(__file__).resolve().parent / "datos"
ESCENA = re.compile(r"^S2[A-D]_\d{2}[A-Z]{3}_\d{8}_\d_L2A$")
FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CATALOGO = "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/"


def bajar(item_id):
    if not ESCENA.match(item_id):
        raise SystemExit(f"Identificador de escena no válido: {item_id!r}")
    pedido = urllib.request.Request(CATALOGO + item_id, headers={"User-Agent": "ojo-de-dios-prueba"})
    item = json.load(urllib.request.urlopen(pedido, timeout=60))
    with rasterio.Env(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), \
            rasterio.open(item["assets"]["visual"]["href"]) as src:
        limites = transform_bounds("EPSG:4326", src.crs, *BBOX)
        ventana = from_bounds(*limites, transform=src.transform)
        datos = src.read(window=ventana)
        origen = src.window_transform(ventana)
        destino_tr, ancho, alto = calculate_default_transform(src.crs, "EPSG:4326", datos.shape[2], datos.shape[1], *limites)
        destino = np.zeros((3, alto, ancho), np.uint8)
        for banda in range(3):
            reproject(datos[banda], destino[banda], src_transform=origen, src_crs=src.crs,
                      dst_transform=destino_tr, dst_crs="EPSG:4326", resampling=Resampling.bilinear)
    fecha = item["properties"]["datetime"][:10]
    if not FECHA.match(fecha):  # el nombre del archivo no puede depender de texto arbitrario de la API
        raise SystemExit(f"Fecha inesperada en la escena: {fecha!r}")
    ruta = CARPETA / f"{fecha}.tif"
    with rasterio.open(ruta, "w", driver="GTiff", width=ancho, height=alto, count=3, dtype="uint8",
                       crs="EPSG:4326", transform=destino_tr, photometric="RGB") as d:
        d.write(destino)
    print(ruta, f"{ancho} x {alto} px, nubes segun la escena: {item['properties']['eo:cloud_cover']} %")
    return ruta


def analizar(ruta_antes, ruta_despues, salida):
    imagenes, limites = [], []
    for ruta in (ruta_antes, ruta_despues):
        with open(ruta, "rb") as f:
            limites.append(Limites(**limites_geotiff(f)))
        imagenes.append(cv2.cvtColor(np.array(Image.open(ruta).convert("RGB")), cv2.COLOR_RGB2BGR))
    r = comparar(imagenes[0], limites[0], imagenes[1], limites[1])
    print(f"zonas={len(r.detecciones)} area={r.area_perdida_m2 / 1e4:.1f} ha  cobertura "
          f"{r.cobertura_antes_pct} % -> {r.cobertura_despues_pct} %  nubes={r.nubes_pct} %")
    print("tipos:", dict(Counter(d.tipo_cambio for d in r.detecciones)))
    cv2.imwrite(str(salida), np.hstack([imagenes[0], imagenes[1], r.imagen_resultado]))


if __name__ == "__main__":
    antes_id, despues_id = sys.argv[1], sys.argv[2]
    CARPETA.mkdir(exist_ok=True)
    analizar(bajar(antes_id), bajar(despues_id), CARPETA / "resultado.jpg")
