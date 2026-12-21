# Imágenes reales de la demo (Sentinel-2)

Son tres recortes en **color verdadero** del producto `visual` de **Sentinel-2 L2A**, de 10 m por píxel. Se reproyectaron a WGS84 (EPSG:4326) como GeoTIFF y se comprimieron sin pérdida (DEFLATE).

| Archivo | Escena | Nubes en la escena |
|---|---|---|
| `sentinel2_2022-08-24.tif` | `S2A_19LDF_20220824_0_L2A` | 0,01 % |
| `sentinel2_2023-08-29.tif` | `S2A_19LDF_20230829_0_L2A` | 0,71 % |
| `sentinel2_2024-08-13.tif` | `S2A_19LDF_20240813_0_L2A` | 0,06 % |

- **Zona.** Recorte de 69,9152° a 69,8648° O y de 12,9698° a 13,0201° S: el frente de minería aurífera de La Pampa, en Madre de Dios (Perú). Mide unos 5,5 × 5,5 km.
- **Fechas.** Las tres son de agosto, en temporada seca, para que el cambio de estación no se confunda con pérdida de bosque.
- **Origen.** Catálogo público Earth Search (Element 84), servido desde AWS Open Data. Se descargó sin cuenta ni registro, con `herramientas/sentinel2_publico.py`.
- **Licencia.** Los datos de Sentinel-2 son de acceso libre y gratuito según la política de datos de Copernicus, que exige citar la fuente:

  > **Contiene datos Copernicus Sentinel modificados (2022, 2023 y 2024).**

**En la demo, estas imágenes satelitales reales simulan los vuelos del dron.** La concesión «Zona de estudio (imágenes reales Sentinel-2)» y su titular, «Bosques de Ejemplo S.A.C.», son **ficticios**: no existe una concesión con ese nombre en esta zona.
