# Métricas del detector

Este documento compara el **detector original** (commit `018a068`, el del expediente) con el **detector actual**, sobre los mismos datos y contra una verdad de terreno. Para reproducirlo:

```
python herramientas/evaluar_detector.py              # escenarios sintéticos
python herramientas/evaluar_detector.py --sentinel   # además, el par real de Sentinel-2 (requiere rasterio)
```

El cálculo de las métricas está en `analisis/metricas.py` y tiene sus propias pruebas (`analisis/test_metricas.py`).

## Qué se mide

**Por píxel.** Responde a la pregunta «¿delimita bien el área perdida?».
- **Precisión:** de lo que el detector marcó como pérdida, qué fracción lo era.
- **Recall:** de la pérdida real, qué fracción marcó.
- **F1:** la media armónica de las dos anteriores.
- **IoU:** la intersección entre lo marcado y lo real, dividida por su unión.

**Por zona.** Es lo que vive el analista.
- **Cambios hallados:** cuántos cambios reales toca al menos una alerta.
- **Zonas falsas:** cuántas alertas no tocan ningún cambio real. Cada una es una revisión inútil para el analista y una falsa alarma para el cliente.

Un «—» significa que la métrica no está definida. Por ejemplo, no hay recall sin cambios reales.

## 1. Escenarios sintéticos (verdad de terreno exacta)

La escena mide 900 × 900 px, unos 3,3 km por lado (3,7 m/px). Tiene tres cambios dibujados: dos claros y una trocha. Como los cambios se dibujan, se sabe exactamente qué píxel cambió.

| Escenario | Detector | Precisión | Recall | F1 | IoU | Cambios hallados | Zonas falsas | Área falsa (ha) |
|---|---|---|---|---|---|---|---|---|
| Referencia (arena de minería) | original | 0,99 | 0,97 | 0,98 | 0,96 | 3/3 | 0 | 0,11 |
| | actual | 0,98 | 0,98 | 0,98 | 0,96 | 3/3 | 0 | 0,42 |
| Temporada seca con cambios | original | 0,15 | 0,99 | 0,26 | 0,15 | 3/3 | **397** | 98,47 |
| | actual | 0,96 | 0,99 | **0,97** | 0,95 | 3/3 | 0 | 0,81 |
| Claros de suelo oscuro (1,2×) | original | 0,99 | 0,97 | **0,98** | 0,96 | 3/3 | 0 | 0,11 |
| | actual | 1,00 | 0,59 | 0,74 | 0,59 | 2/3 | 0 | 0,00 |
| Claros más oscuros que el bosque (0,94×) | original | 0,98 | 0,98 | **0,98** | 0,96 | 3/3 | 0 | 0,41 |
| | actual | 1,00 | 0,58 | 0,73 | 0,58 | 2/3 | 0 | 0,00 |
| Quema, ceniza (0,54×) | original | 0,95 | 0,99 | **0,97** | 0,94 | 3/3 | 0 | 0,87 |
| | actual | 1,00 | 0,69 | 0,82 | 0,69 | 2/3 | 0 | 0,00 |
| Nube sobre un claro | original | 0,36 | 0,97 | 0,53 | 0,36 | 3/3 | **26** | 29,77 |
| | actual | 0,76 | 0,28 | 0,41 | 0,26 | 2/3 | 0 | 1,55 |
| Desalineación de 2 px | original | 0,99 | 0,97 | 0,98 | 0,96 | 3/3 | 1 | 0,15 |
| | actual | 0,97 | 0,98 | 0,98 | 0,96 | 3/3 | 1 | 0,46 |
| Sin cambios: una nube | original | 0,00 | — | — | — | — | **28** | 26,04 |
| | actual | — | — | — | — | — | 0 | 0,00 |
| Sin cambios: dosel seco | original | 0,00 | — | — | — | — | **453** | 133,01 |
| | actual | — | — | — | — | — | 0 | 0,00 |

**Resumen honesto.**
- **El F1 medio casi no cambia.** En los 7 escenarios con cambios reales, el original promedia 0,81 y el actual 0,80. Pero el promedio esconde lo importante:
  - **El original genera 905 alertas falsas en total** en estos escenarios; el actual, 1. Con el original, el analista revisaría cientos de alertas por una nube o por la temporada seca, y el sistema dejaría de ser útil.
  - **El actual pierde recall en los claros oscuros:** encuentra los dos claros, pero no la trocha angosta y oscura (F1 de 0,73 a 0,82). Es el costo de exigir evidencia de suelo expuesto. Antes de N7 ese F1 era 0.
- **«Nube sobre un claro»: el recall de 0,28 es esperable, no un error.** La nube tapa la mayor parte del claro grande, y el actual se niega a afirmar lo que no ve: informa el porcentaje tapado y lo pinta de celeste. El original «acierta» porque marca la nube entera como pérdida, junto con 26 zonas falsas.
- **Desalineación de 2 px:** los dos dan 1 zona falsa chica. El corregistro sigue pendiente.

## 2. Par real de Sentinel-2 (La Pampa, Madre de Dios, 2022 → 2024)

**No hay verdad de campo.** Se usa como **referencia independiente** la pérdida según el **NDVI**, calculado con las bandas roja (B04) e infrarroja cercana (B08) de las mismas escenas. El detector no ve el infrarrojo: trabaja solo con la imagen en color verdadero. El NDVI es el índice estándar de vegetación, pero también se equivoca: no es la verdad. Para no depender de un solo umbral se dan dos referencias:
- **estricta:** bosque denso que queda casi sin vegetación;
- **amplia:** cualquier caída clara del NDVI.

| Referencia NDVI | Detector | Precisión | Recall | F1 | IoU | Zonas NDVI halladas | Zonas sin respaldo NDVI | Área sin respaldo (ha) |
|---|---|---|---|---|---|---|---|---|
| Estricta: 12,5 ha en 19 zonas (NDVI ≥ 0,7 → ≤ 0,5, caída ≥ 0,2) | original | 0,35 | 0,95 | 0,51 | 0,34 | 19/19 | 7 | 22,31 |
| | actual | 0,35 | 0,90 | 0,50 | 0,34 | 19/19 | 12 | 20,99 |
| Amplia: 27,9 ha en 36 zonas (NDVI ≥ 0,6 → ≤ 0,65, caída ≥ 0,12) | original | 0,60 | 0,73 | 0,66 | 0,49 | 14/36 | 3 | 13,81 |
| | actual | 0,60 | 0,69 | 0,64 | 0,47 | **20/36** | 3 | 13,01 |

**Lectura.**
- **Las 19 pérdidas fuertes según NDVI las encuentran los dos detectores.** Con la referencia amplia, el actual encuentra 20 de 36 zonas y el original 14.
- **La precisión por píxel es de 0,35 a 0,60** porque los polígonos de las alertas son más amplios que la pérdida estricta de NDVI. El cierre morfológico de 25 m une fragmentos y abarca bordes.
- **Las «zonas sin respaldo NDVI»** son 3 con la referencia amplia y de 7 a 12 con la estricta, en su mayoría claros chicos. Pueden ser falsas alarmas o pérdidas reales que el NDVI no marca, como suelo con rebrote: sin visita de campo no se puede saber.
- **En imágenes reales sin nubes ni cambio de temporada,** los dos detectores rinden parecido. Lo que el actual mejora es la robustez de la sección 1, porque en Madre de Dios llueve y nubla de noviembre a abril.

## 3. Qué es visión clásica y qué sería machine learning

**Lo que hay hoy es visión por computadora clásica, sin aprendizaje.** Cada paso es una regla escrita a mano y explicable:

1. **ExG = 2g − r − b**, un índice de verdor sobre RGB normalizado.
2. **Otsu**, que elige el umbral que separa vegetación de no vegetación en el histograma de cada imagen. Es estadística sobre una sola escena, no un modelo entrenado.
3. **Reglas físicas:** el suelo expuesto se aclara o queda sin verdor; las nubes son claras y sin color.
4. **Morfología** (apertura y cierre en metros) y componentes conexos para formar zonas.

Los umbrales (1,3, 10 %, 0,5 ha, etc.) se fijaron a mano, midiendo escenarios. **No se aprendieron de datos.** Por eso no hay conjuntos de entrenamiento ni de prueba: lo que hay son pruebas de regresión (`analisis/test_robustez.py`) y estas métricas.

**Ventajas de este enfoque:**
- es explicable ante una autoridad como ARFFS o SERFOR;
- no necesita datos etiquetados;
- corre en CPU en segundos.

**Desventaja:** sus límites son los de sus reglas. Por ejemplo, no ve la trocha oscura angosta y no garantiza detectar quemas reales.

### Fase 2: el modelo que tendría que superar esta línea base

- **Modelo.** Una red de segmentación de cambios **siamesa**: un mismo codificador procesa las dos fechas y se comparan sus rasgos. Ejemplos son FC-Siam-diff o una U-Net siamesa con un codificador ResNet-18 preentrenado. Recibe el par antes/después y devuelve una máscara de pérdida. Si los datos son pocos, un paso intermedio razonable es un Random Forest por píxel con ExG, brillo, textura y diferencias como variables.
- **Datos.**
  - **Etiquetas propias:** cada decisión del analista, que `RevisionAlerta` ya guarda con autor y fecha. Las confirmadas son positivos y las descartadas son **negativos difíciles**, justo lo que la regla confunde. Son etiquetas por zona: para segmentar hay que ajustar los polígonos a mano.
  - **Etiquetas públicas,** para empezar antes de tener volumen propio: alertas y mapas de pérdida de bosque sobre Sentinel-2 en Madre de Dios. Hay que revisar la licencia de cada fuente antes de usarla.
  - **Partición espacial y temporal:** se entrena con unas zonas y años y se evalúa con otros. Con una partición al azar, los píxeles vecinos «filtran» la respuesta y las métricas salen infladas.
- **Métrica que debe superar.** Se toma el detector actual como línea base, en el mismo conjunto de evaluación retenido:
  1. **F1 por zona** mayor que el de la regla, y **zonas falsas por cada 100 km²** iguales o menores. Es lo que siente el analista.
  2. **IoU por píxel** mayor. Es lo que importa para las hectáreas del informe.
  3. **Condición eliminatoria:** pasar los escenarios de `analisis/test_robustez.py` (nube, temporada seca, sombra, bruma) con 0 zonas falsas. Un modelo que mejora el F1 pero vuelve a las falsas alarmas por nube no entra.
- **Integración.** Detrás de la misma interfaz `comparar(antes, despues, …) → Resultado`. La regla queda como respaldo (ADR 0004).
