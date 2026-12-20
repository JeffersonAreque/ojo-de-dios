# De dónde salen las imágenes y si se pueden publicar

Revisado el 2026-12-20. «Verificado» quiere decir que se leyó en la fuente oficial. «Sin verificar» quiere decir que no se pudo confirmar, y no debe tomarse como permitido.

## Imágenes que analiza la demo

| Qué | Origen | ¿Se puede publicar? |
|---|---|---|
| Las dos fechas del vuelo de demostración (`cargar_demo`) | **Sintéticas.** Las genera `analisis/sintetico.py` con OpenCV: bosque de círculos verdes, un río, un claro previo, y dos claros y una trocha en la fecha «después». No vienen de ninguna foto ni satélite. | **Sí.** Son código del proyecto, bajo su licencia MIT (`LICENSE`). |
| Análisis, recortes antes/después e informes PDF de la demo | Derivados de las imágenes sintéticas anteriores. | **Sí**, por la misma razón. |

## Imágenes en `docs/img/`

| Archivo | Origen | ¿Se puede publicar? |
|---|---|---|
| `sentinel2-la-pampa-2022-2024.jpg`, `sentinel2-la-pampa-entre-temporadas.jpg` | Escenas Sentinel-2 L2A de AWS Open Data (Earth Search). No piden registro. Las procesó `herramientas/sentinel2_publico.py`. | **Sí, con atribución.** Los datos Sentinel de Copernicus son libres y abiertos; la condición es indicar «Contiene datos Copernicus Sentinel modificados (año)». La atribución está bajo las imágenes, en `ROBUSTEZ.md`. |
| `app-detalle-alerta.jpg` | Captura de la app. El mapa muestra la imagen **sintética** de la demo y nombres ficticios. | **Sí.** |
| `app-inicio.jpg` | Captura de la app. Se ve el **mapa base de Esri** (World Imagery), con su crédito «Imágenes © Esri» visible. | **Sin verificar para Esri** (ver abajo). Si prefieres no depender de eso, se puede repetir la captura con la capa «Calles» o con las imágenes sintéticas. |

## Imágenes de la interfaz (`static/img/`)

| Archivo | Origen | ¿Se puede publicar? |
|---|---|---|
| `dosel.jpg` (fondo del login) | **Reemplazada el 20/12/2026**, porque la anterior era de origen desconocido. La nueva es un recorte a resolución nativa (10 m, 1600 × 890 px) de la escena Sentinel-2 L2A `S2A_19LDF_20240813_0_L2A`, producto *visual* de [Earth Search / AWS Open Data](https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/S2A_19LDF_20240813_0_L2A), que no pide registro. Esquina suroeste en −12,90°, −69,75°. | **Sí.** Los datos Sentinel de Copernicus son libres y abiertos con atribución; el login la muestra: «Contiene datos Copernicus Sentinel modificados (2024)». La imagen anterior sigue en el historial de git. |
| `icono-192.png`, `icono-512.png` | Agregados por ti (commit `9305de8`). | Se asume que son tuyos. |
| `static/vendor/leaflet*/images/` | Íconos de Leaflet y Leaflet.draw. | **Sí**, con las licencias de esas librerías: BSD-2 (Leaflet) y MIT (Leaflet.draw). |

## Mapas base que la app pide a servicios externos

La app **no copia** estos mapas: el navegador los pide al servicio cada vez que se muestra el mapa. Aun así, su uso tiene condiciones.

| Capa | Servicio | Condiciones |
|---|---|---|
| «Sentinel-2 (2023)» | EOX, *Sentinel-2 cloudless* (`tiles.maps.eox.at`) | **Verificado** en [cloudless.eox.at/documentation/license](https://cloudless.eox.at/documentation/license) y [cloudless.eox.at/license-legal](https://cloudless.eox.at/license-legal/): <ul><li>uso **no comercial** gratis, bajo CC BY-NC-SA 4.0;</li><li>uso **comercial** solo con una licencia pagada de EOX. Un mapa dentro de un servicio para clientes cuenta como uso, y un producto bajo tu nombre necesita su propia licencia;</li><li>la atribución debe verse en el mapa. Desde este PR se muestra como pide EOX: producto, enlace, autor, aviso de Copernicus y licencia.</li></ul> Para el proyecto académico está bien. **Si Ojo de Dios se ofrece a concesionarias como servicio de pago, hay que licenciar EOX o quitar esa capa.** |
| «Satélite alta resolución» | Esri World Imagery (`server.arcgisonline.com`) | **Sin verificar.** No se pudieron leer los términos de Esri: la página del recurso solo carga con JavaScript y el PDF de condiciones no se pudo extraer. No se sabe si un uso comercial exige una cuenta o suscripción de ArcGIS. Antes de un uso comercial, revisa las condiciones de Esri o consúltale por escrito. |
| «Calles» | OpenStreetMap | Datos abiertos (ODbL), con atribución a los colaboradores de OpenStreetMap; desde este PR la atribución enlaza a su página de derechos de autor. Los servidores de teselas de OSM tienen una política de uso justo: con mucho tráfico conviene un proveedor propio. |
