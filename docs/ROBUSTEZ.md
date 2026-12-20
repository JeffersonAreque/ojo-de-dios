# Robustez del detector

Qué garantiza hoy el detector (`analisis/detector.py`, ExG + Otsu + morfología) y qué no. Cada fila es una prueba de `analisis/test_robustez.py`, así que este documento no puede quedar desactualizado sin que la suite lo note.

Escenario base: el par sintético de `analisis/sintetico.py`, 900 × 900 px sobre ~3,3 km (≈ 3,6 m/px), con tres cambios reales: dos claros de minería y una trocha, en total ≈ 16,7 ha.

## Lo que resiste (pruebas que deben pasar)

| Escenario | Resultado medido | Prueba |
|---|---|---|
| Referencia | 3 zonas (2 pérdidas y 1 trocha), 16,65 ha | `test_referencia_encuentra_los_tres_cambios_reales` |
| Sin cambios | 0 zonas | `test_sin_cambios_no_hay_alertas` |
| Desalineación de 1 px (~4 m) | 0 zonas | `test_desalineacion_de_un_pixel_no_genera_alertas` |
| Sombra de nube (35 % de brillo) | 0 zonas | `test_sombra_de_nube_no_genera_alertas` |
| Escena entera 50 % más oscura | 0 zonas | `test_escena_mas_oscura_no_genera_alertas` |
| Bruma del 40 % | 0 zonas | `test_bruma_no_genera_alertas` |
| La misma escena a 1,8 y 1,2 m/px | 3 zonas en las tres escalas; área de 16,65 a 17,19 ha (+3,2 %) | `test_triple_de_resolucion_da_las_mismas_zonas` |
| Imagen de dron (0,55 m/px) frente a la misma escena a 1 m/px | Mismo tamaño de trabajo, mismas zonas y área (±5 %) | `test_una_imagen_de_dron_se_analiza_a_la_resolucion_de_trabajo` |

## Limitaciones conocidas (marcadas `expectedFailure`, para la etapa 3b)

| Escenario | Resultado medido | Por qué falla |
|---|---|---|
| Una nube blanca (r ≈ 250 m) sin cambios reales | 28 zonas falsas, 25,2 ha | La nube tiene ExG bajo, igual que el suelo desnudo: el método no distingue «no se ve» de «no hay bosque». |
| Dosel «seco» (más rojo), sin cambios reales | 449 zonas falsas, 117 ha | Otsu se adapta a cada imagen: si todo el bosque pierde verdor, el umbral baja y el bosque sano cae debajo. |
| Nube sobre un cambio real | 38,6 ha en lugar de 16,7 | Lo que tapa la nube se suma como pérdida. |

## Fuera de lo garantizado

- **Desalineación de 2 px o más** (~7 m con 3,6 m/px). Con 2 px aparece 1 zona falsa de 0,67 ha; con 4 px, 3 zonas y 4,1 ha. Los bordes del bosque se desplazan y parecen pérdida. Requisito operativo: la georreferenciación de las dos fechas debe coincidir en un píxel. Corregirlo exige corregistrar las imágenes (por ejemplo, correlación de fase), lo que no está en el plan actual.

## Escalas físicas del método (M2)

Desde la etapa 3a, las escalas están en **metros** y no en píxeles, por eso el resultado no depende de la resolución:

| Parámetro | Valor | Para qué |
|---|---|---|
| `RESOLUCION_TRABAJO_M` | 1,0 m | Las imágenes más finas se remuestrean a 1 m/px. Alcanza para zonas de 300 m² y trochas de 3–5 m, y acota el costo. |
| `SUAVIZADO_SIGMA_M` | 4 m | Quita del índice de verdor la textura de copas y las sombras sueltas. |
| `APERTURA_M` | 3 m | Borra píxeles sueltos y conserva trochas de 3 m o más. |
| `CIERRE_M` | 25 m | Une fragmentos de una misma zona. |

Cada escala tiene además un mínimo en píxeles (1,1 / 3 / 7), porque con imágenes gruesas no se puede bajar del ruido de un píxel. Con la imagen base (3,6 m/px), apertura y cierre quedan en sus valores anteriores (3 y 7 px). El suavizado cambia muy poco (sigma de 1,1 px, ahora con un núcleo algo más ancho), y la referencia pasó de 16,66 a 16,65 ha.

Validado solo con imágenes sintéticas. La prueba con un par real de Sentinel-2 y con fotos aéreas está en la etapa 3b.
