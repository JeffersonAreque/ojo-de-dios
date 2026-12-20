"""Evalúa el detector original (commit 018a068) y el actual contra una verdad de terreno.

Genera las tablas de docs/METRICAS-DETECTOR.md:
  python herramientas/evaluar_detector.py              # escenarios sintéticos
  python herramientas/evaluar_detector.py --sentinel   # además, el par real de Sentinel-2

Escenarios sintéticos: la verdad de terreno es exacta, porque los cambios se dibujan.
Sentinel-2: no hay verdad de campo. Se usa como REFERENCIA INDEPENDIENTE la pérdida según el NDVI
(bandas roja e infrarroja cercana de las mismas escenas), que el detector no ve: trabaja solo con
RGB. Requiere rasterio (no es dependencia de la app) y descarga datos públicos sin registro.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DEBUG", "1")
import django  # noqa: E402

django.setup()
import cv2  # noqa: E402
import numpy as np  # noqa: E402

from analisis import detector as actual  # noqa: E402
from analisis.metricas import metricas_pixel, metricas_zona, rasterizar  # noqa: E402
from analisis.sintetico import generar_par  # noqa: E402

COMMIT_ORIGINAL = "018a068"
LIM = dict(norte=-12.800, sur=-12.830, este=-69.270, oeste=-69.300)
W = H = 900
ARENA = (150, 180, 200)


def detector_original():
    codigo = subprocess.run(["git", "show", f"{COMMIT_ORIGINAL}:analisis/detector.py"], cwd=RAIZ,
                            capture_output=True, check=True).stdout
    ruta = Path(tempfile.mkdtemp()) / "detector_original.py"
    ruta.write_bytes(codigo)
    spec = importlib.util.spec_from_file_location("detector_original", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def escena(suelo=ARENA, trocha=True):
    """Par de referencia con los cambios pintados del color `suelo`, y su verdad de terreno."""
    antes, _ = generar_par()
    despues = antes.copy()
    ruido = np.random.default_rng(8).integers(-6, 7, despues.shape, dtype=np.int16)
    despues = np.clip(despues.astype(np.int16) + ruido, 0, 255).astype(np.uint8)
    verdad = np.zeros((H, W), np.uint8)
    for img, color in ((despues, suelo), (verdad, 1)):
        cv2.ellipse(img, (int(W * 0.62), int(H * 0.55)), (int(W * 0.07), int(H * 0.05)), 20, 0, 360, color, -1)
        cv2.ellipse(img, (int(W * 0.30), int(H * 0.50)), (int(W * 0.03), int(H * 0.025)), 0, 0, 360, color, -1)
        if trocha:
            cv2.line(img, (int(W * 0.45), int(H * 0.70)), (int(W * 0.85), int(H * 0.93)), color, max(W // 300, 3))
    return antes, despues, verdad.astype(bool)


def secar(img):
    s = img.astype(np.int16)
    s[..., 2] += 35
    s[..., 1] -= 10
    return np.clip(s, 0, 255).astype(np.uint8)


def con_nube(img, centro=(450, 300), radio=70):
    n = img.copy()
    cv2.circle(n, centro, radio, (235, 235, 235), -1)
    return cv2.GaussianBlur(n, (31, 31), 0)


def escenarios():
    antes, despues, verdad = escena()
    nada = np.zeros((H, W), bool)
    corrido = np.roll(despues, 2, axis=1)  # desalineación de 2 px
    yield "Referencia (arena de minería)", antes, despues, verdad
    yield "Temporada seca con cambios", antes, secar(despues), verdad
    for nombre, suelo in (("Claros de suelo oscuro, 1,2×", (75, 95, 110)),
                          ("Claros más oscuros que el bosque, 0,94×", (60, 75, 85)),
                          ("Quema (ceniza), 0,54×", (40, 40, 45))):
        a, d, v = escena(suelo)
        yield nombre, a, d, v
    yield "Nube sobre un claro", antes, con_nube(despues, (int(W * 0.62), int(H * 0.55)), 90), verdad
    yield "Desalineación de 2 px", antes, corrido, np.roll(verdad, 2, axis=1)
    yield "Sin cambios: una nube", antes, con_nube(antes), nada
    yield "Sin cambios: dosel seco", antes, secar(antes), nada


def evaluar(modulo, a, d, verdad, lim_a=LIM, lim_d=LIM):
    r = modulo.comparar(a, modulo.Limites(**lim_a), d, modulo.Limites(**lim_d))
    pred = rasterizar(r.detecciones, modulo.Limites(**lim_a), verdad.shape)
    return metricas_pixel(pred, verdad), metricas_zona(pred, verdad), pred


def fmt(x):
    return "—" if x is None else f"{x:.2f}"


def imprimir(nombre, resultados, m2_px):
    for etiqueta, (p, z, _) in resultados:
        print(f"| {nombre} | {etiqueta} | {fmt(p.precision)} | {fmt(p.recall)} | {fmt(p.f1)} | {fmt(p.iou)} "
              f"| {z.encontradas}/{z.verdaderas} | {z.falsas} | {p.falsos_px * m2_px / 1e4:.2f} |")


def sintetico(original):
    m2_px = actual.Limites(**LIM).ancho_m / W * actual.Limites(**LIM).alto_m / H
    print("| Escenario | Detector | Precisión | Recall | F1 | IoU | Cambios hallados | Zonas falsas | Área falsa (ha) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for nombre, a, d, v in escenarios():
        imprimir(nombre, [("original", evaluar(original, a, d, v)), ("actual", evaluar(actual, a, d, v))], m2_px)


def sentinel(original):
    import rasterio
    from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds
    from rasterio.windows import from_bounds

    sys.path.insert(0, str(RAIZ / "herramientas"))
    import sentinel2_publico as s2

    from vuelos.georef import limites_geotiff

    def banda(item_id, clave):
        import json
        import urllib.request
        pedido = urllib.request.Request(s2.CATALOGO + item_id, headers={"User-Agent": "ojo-de-dios-prueba"})
        item = json.load(urllib.request.urlopen(pedido, timeout=60))
        # Los metadatos declaran offset -0,1, pero estos COG de Earth Search ya vienen armonizados:
        # el rojo del bosque llega en ~360 (reflectancia 0,036, lo esperable). Con el offset quedaría
        # negativa, algo físicamente imposible. Por eso solo se aplica la escala.
        escala = item["assets"][clave].get("raster:bands", [{}])[0].get("scale", 1e-4)
        with rasterio.Env(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), \
                rasterio.open(item["assets"][clave]["href"]) as src:
            limites = transform_bounds("EPSG:4326", src.crs, *s2.BBOX)
            ventana = from_bounds(*limites, transform=src.transform)
            datos = src.read(1, window=ventana).astype(np.float32)
            tr, ancho, alto = calculate_default_transform(src.crs, "EPSG:4326", datos.shape[1], datos.shape[0], *limites)
            destino = np.zeros((alto, ancho), np.float32)
            reproject(datos, destino, src_transform=src.window_transform(ventana), src_crs=src.crs,
                      dst_transform=tr, dst_crs="EPSG:4326", resampling=Resampling.bilinear)
        return destino * escala

    escenas = ("S2A_19LDF_20220824_0_L2A", "S2A_19LDF_20240813_0_L2A")
    rutas = [s2.bajar(e) for e in escenas]
    imgs, lims = [], []
    for ruta in rutas:
        with open(ruta, "rb") as f:
            lims.append(limites_geotiff(f))
        imgs.append(cv2.imread(str(ruta), cv2.IMREAD_COLOR))
    ndvi = []
    for e in escenas:
        rojo, nir = banda(e, "red"), banda(e, "nir")
        ndvi.append((nir - rojo) / np.maximum(nir + rojo, 1e-4))
    alto, ancho = imgs[0].shape[:2]
    ndvi = [cv2.resize(n, (ancho, alto), interpolation=cv2.INTER_AREA) for n in ndvi]
    m2_px = actual.Limites(**lims[0]).ancho_m / ancho * actual.Limites(**lims[0]).alto_m / alto
    # Dos referencias, para no depender de un solo umbral: la estricta (bosque denso que queda casi
    # sin vegetación) y la amplia (cualquier caída clara del NDVI).
    print("| Referencia NDVI | Detector | Precisión | Recall | F1 | IoU | Zonas NDVI halladas "
          "| Zonas sin respaldo NDVI | Área sin respaldo (ha) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for nombre, (min_antes, max_despues, caida) in (("estricta", (0.70, 0.50, 0.20)), ("amplia", (0.60, 0.65, 0.12))):
        ref = (ndvi[0] >= min_antes) & (ndvi[1] <= max_despues) & (ndvi[0] - ndvi[1] >= caida)
        ref = cv2.morphologyEx(ref.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)).astype(bool)
        n, etiquetas, stats, _ = cv2.connectedComponentsWithStats(ref.astype(np.uint8))
        for i in range(1, n):  # mismo mínimo que las alertas: 300 m²
            if stats[i, cv2.CC_STAT_AREA] * m2_px < 300:
                ref[etiquetas == i] = False
        etiqueta = (f"{nombre}: {ref.sum() * m2_px / 1e4:.1f} ha en {metricas_zona(ref, ref).verdaderas} zonas "
                    f"(NDVI ≥ {min_antes} → ≤ {max_despues}, caída ≥ {caida})")
        imprimir(etiqueta, [("original", evaluar(original, imgs[0], imgs[1], ref, lims[0], lims[1])),
                            ("actual", evaluar(actual, imgs[0], imgs[1], ref, lims[0], lims[1]))], m2_px)


if __name__ == "__main__":
    original = detector_original()
    sintetico(original)
    if "--sentinel" in sys.argv:
        sentinel(original)
