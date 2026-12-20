# Robustez del detector

Qué garantiza hoy el detector (`analisis/detector.py`) y qué no. Cada fila de las tablas sintéticas es una prueba de `analisis/test_robustez.py`: si el comportamiento cambia, la suite falla.

## Cómo decide

1. Recorta las dos imágenes a la zona común. Si son más finas que 1 m/px, las lleva a esa **resolución de trabajo**.
2. Calcula el índice de verdor ExG y un umbral de Otsu para cada fecha.
3. Marca como **no visible** lo que cualquiera de las dos fechas no deja ver:
   - **nubes:** píxeles muy claros y casi sin color (V ≥ 210 y S ≤ 30 en HSV), con un margen de 60 m;
   - **bordes sin datos:** negro puro, como el que deja la reproyección de un GeoTIFF.
4. **Pérdida** = píxel visible que tenía vegetación, ya no la tiene **y además se aclaró** al menos un 30 %. El brillo se mide respecto de la mediana de lo visible en cada escena, por eso no influyen la exposición ni la bruma.
5. Limpia y agrupa con morfología en metros (apertura de 3 m, cierre de 25 m) y descarta las zonas de menos de 300 m².

La condición del aclarado (paso 4) separa el suelo expuesto del bosque que solo cambió de color en la temporada seca:
- arena de minería: brillo relativo de 1,87 o más;
- dosel seco: de 1,00 a 1,02.

## Escena sintética

Par de `analisis/sintetico.py`: 900 × 900 px sobre ~3,3 km (≈ 3,6 m/px), con tres cambios reales (dos claros de minería y una trocha) que suman ≈ 16,6 ha.

| Escenario | Antes de la etapa 3 | Ahora | Prueba |
|---|---|---|---|
| Referencia | 3 zonas, 16,66 ha | 3 zonas, 16,64 ha | `test_referencia_encuentra_los_tres_cambios_reales` |
| Sin cambios | 0 | 0 | `test_sin_cambios_no_hay_alertas` |
| Desalineación de 1 px (~4 m) | 0 | 0 | `test_desalineacion_de_un_pixel_no_genera_alertas` |
| Sombra de nube | 0 | 0 | `test_sombra_de_nube_no_genera_alertas` |
| Escena 50 % más oscura | 0 | 0 | `test_escena_mas_oscura_no_genera_alertas` |
| Bruma del 40 % | 0 | 0 | `test_bruma_no_genera_alertas` |
| **Nube blanca** (r ≈ 250 m) | **28 zonas falsas, 25,2 ha** | 0 zonas; informa la nube | `test_una_nube_no_se_confunde_con_deforestacion` |
| **Dosel seco** (temporada) | **449 zonas falsas, 117 ha** | 0 | `test_el_dosel_seco_no_se_confunde_con_deforestacion` |
| Cambios reales en temporada seca | — | Las 3 zonas | `test_en_temporada_seca_los_cambios_reales_se_siguen_detectando` |
| **Nube sobre un cambio real** | **38,6 ha** (la nube contaba como pérdida) | 4,7 ha (solo lo visible) | `test_una_nube_sobre_un_cambio_no_infla_el_area` |
| Media escena nublada | — | Detecta la trocha visible; umbral estable | `test_con_media_escena_nublada_se_detecta_lo_visible`, `test_una_nube_grande_no_altera_el_umbral_de_la_imagen` |
| Bordes sin datos (22 % negro) | Cobertura 74 % (falsa) | Cobertura igual a la de antes | `test_los_pixeles_sin_datos_no_cuentan` |
| Misma escena a 1,8 y 1,2 m/px | 4 y 5 zonas | 3 y 3 zonas | `test_triple_de_resolucion_da_las_mismas_zonas` |
| Dron (0,55 m/px) frente a 1 m/px | — | Mismas zonas y área (±5 %) | `test_una_imagen_de_dron_se_analiza_a_la_resolucion_de_trabajo` |

## Par real de Sentinel-2 (La Pampa, Madre de Dios)

Escenas L2A públicas de AWS Open Data, que no piden registro. Se recortaron ~4 × 4 km (402 × 402 px, ≈ 10,8 m/px tras reproyectar) y se leyeron con el mismo código de la app. Para reproducirlo: `herramientas/sentinel2_publico.py`.

| Par | Resultado | Lectura |
|---|---|---|
| 24/08/2022 → 13/08/2024 (misma temporada, 0,01 % y 0,06 % de nubes) | 21 zonas, 28,2 ha; cobertura 97,2 % → 95,5 % | Detecta el avance del frente minero (abajo a la izquierda) y los claros nuevos a lo largo de las trochas. Algunos parches pardos poco contrastados de la trocha central quedan sin detectar. |
| 24/08/2022 → 25/11/2022 (temporadas distintas, 2,2 % de nubes) | 16 zonas, 16,3 ha; 0,7 % de nubes enmascaradas | Las nubes pequeñas y sus sombras se enmascaran solo en parte, así que alguna zona puede ser un borde de nube. El análisis muestra el aviso de temporadas distintas. |

![Sentinel-2, La Pampa: 2022, 2024 y zonas detectadas](img/sentinel2-la-pampa-2022-2024.jpg)

![Sentinel-2, La Pampa: agosto y noviembre de 2022, con nubes pequeñas](img/sentinel2-la-pampa-entre-temporadas.jpg)

*Contiene datos Copernicus Sentinel modificados (2022, 2024).*

**Lo que este par real no permite afirmar:** no hay una verdad de campo, así que no se puede calcular precisión ni sensibilidad. La evaluación es visual. La regla del aclarado cuesta 1 zona y 3,4 ha (11 %) en el par de 2022 a 2024. A cambio evita las falsas alarmas del dosel seco y las del halo de las nubes (ver la sección siguiente).

## Detector original frente al actual: ¿se volvió demasiado estricto?

Se corrieron las dos versiones sobre los mismos datos:
- **Original:** `analisis/detector.py` en el commit `018a068`, sin cambios hasta el inicio de la etapa 3a.
- **Actual:** la versión que hay ahora en el repositorio.

La columna «cambios reales» cuenta cuántos de los 3 cambios dibujados en la escena (dos claros y una trocha) tienen una zona detectada encima.

| Escena | Original | Actual |
|---|---|---|
| Referencia (arena de minería) | 3 zonas, 16,66 ha (3/3 cambios reales) | 3 zonas, 16,64 ha (3/3) |
| Sin cambios | 0 | 0 |
| Una nube, sin cambios | 28 zonas falsas, 25,2 ha | 0 |
| Dosel seco, sin cambios | 453 zonas falsas, 118,8 ha | 0 |
| Temporada seca con los cambios reales | 400 zonas, 103 ha (2/3) | 3 zonas, 17,4 ha (3/3) |
| **Sentinel-2 real, 2022 → 2024** | 16 zonas, 30,3 ha | 21 zonas, 28,2 ha. Ninguna zona del original desaparece; las 5 de más son pequeñas (0,4 ha en total) |

**Sí: con claros de suelo oscuro, el detector actual es demasiado estricto.** Se repitió la escena de referencia con los claros pintados de suelos cada vez más oscuros:

| Brillo del suelo nuevo respecto del bosque | Original | Actual |
|---|---|---|
| 2,27× (arena de minería) | 3/3 | 3/3 |
| 1,80× | 3/3 | 3/3 |
| 1,55× | 3/3 | 3/3, pero partidos en 10 zonas |
| 1,35× | 3/3 | **1/3** |
| 1,20× o menos | 3/3 | **0/3** |

El original encontraba todos los claros con cualquier suelo, pero con nubes y en temporada seca daba cientos de falsas alarmas. El actual no tiene esas falsas alarmas, pero **no ve un claro cuyo suelo quede poco más claro que el bosque**. Pasa, por ejemplo, con un rozo agrícola con restos de vegetación, con suelo húmedo o con una quema. La minería de La Pampa no se ve afectada, porque deja arena clara.

**Por qué no basta con bajar `ACLARADO_MIN`.** Se probó un barrido del umbral:

| `ACLARADO_MIN` | Dosel seco | Una nube | Suelos 1,35× / 1,20× / 1,07× | Sentinel-2 |
|---|---|---|---|---|
| 1,30 (actual) | 0 | 0 | 1/3 · 0/3 · 0/3 | 21 zonas, 28,2 ha |
| 1,20 | 0 | 7 zonas falsas | 3/3 · 0/3 · 0/3 | 22 zonas, 31,8 ha |
| 1,10 | 0 | 28 zonas falsas | 3/3 · 3/3 · 0/3 | 22 zonas, 34,1 ha |
| sin regla | 449 zonas falsas | 25 zonas falsas | 3/3 · 3/3 · 3/3 | 23 zonas, 34,6 ha |

- **Para el dosel seco** alcanza con cualquier umbral por encima de 1,0.
- **El valor de 1,3 lo fija el halo de las nubes:** el borde difuminado que la máscara de brillo (V ≥ 210) no alcanza. Bajar el umbral recupera los suelos oscuros, pero devuelve las falsas alarmas por nubes.
- **La salida de fondo es mejorar la máscara de nubes**, por ejemplo con un umbral de brillo más bajo cerca de una nube o con la banda SCL cuando la imagen es de Sentinel-2. Con esa máscara se podría bajar `ACLARADO_MIN` a ~1,1.

`test_un_claro_de_suelo_oscuro_se_detecta` deja esta limitación a la vista en la suite, marcada como fallo esperado.

## Fuera de lo garantizado

- **Desalineación de 2 px o más.** Con 2 px aparecen 5 zonas falsas pequeñas (0,48 ha en total); con 4 px, 8 zonas y 3,7 ha. Antes de la etapa 3b eran 1 y 3 zonas, con más área: la regla del aclarado parte los bordes desplazados en trozos menores. Requisito operativo: las dos fechas deben coincidir en un píxel. Corregirlo exige corregistrar las imágenes (por ejemplo, con correlación de fase).
- **Nubes delgadas y sus sombras en imágenes reales.** La máscara RGB solo detecta nubes claras y sin color. Sentinel-2 trae una máscara de nubes propia (banda SCL) que no se usa porque la app recibe imágenes en color verdadero.
- **Arena muy blanca.** Si es tan clara y tan poco saturada como una nube, se enmascara y no se informa. No se observó en La Pampa (la arena tiene color), pero es posible.
- **Claros de suelo oscuro y quemas.** Si el suelo nuevo no queda al menos ~1,5 veces más claro que el bosque, la regla del aclarado no lo marca como pérdida (ver la sección anterior). Una quema, que oscurece el suelo, nunca se marca.
- **Fotos aéreas de dron:** no se probaron con imágenes reales, porque no hubo un ortomosaico disponible. Solo hay pruebas sintéticas de la resolución de trabajo.

## Escalas físicas

| Parámetro | Valor | Para qué |
|---|---|---|
| `RESOLUCION_TRABAJO_M` | 1,0 m | Imágenes más finas se remuestrean a 1 m/px |
| `SUAVIZADO_SIGMA_M` | 4 m | Quita la textura de copas del índice de verdor |
| `APERTURA_M` / `CIERRE_M` | 3 m / 25 m | Borra píxeles sueltos / une fragmentos de una zona |
| `ACLARADO_MIN` | 1,3 | Aclarado mínimo para contar como suelo expuesto |
| `NUBE_BRILLO_MIN`, `NUBE_SATURACION_MAX`, `NUBE_MARGEN_M` | 210, 30, 60 m | Máscara de nubes |
