# 0004. Modelo de segmentación con IA: trabajo futuro (etapa 5)

- **Estado:** propuesta (no implementada)
- **Fecha:** 2026-12

## Contexto

El detector actual es una regla: ExG, Otsu, la condición de aclarado y morfología ([ADR 0001](0001-exg-en-vez-de-ndvi.md)). Sus límites están medidos en `docs/ROBUSTEZ.md`:

- las quemas reales y las trochas oscuras angostas no están garantizadas (los claros oscuros se resolvieron en parte con N7);
- con 2 px o más de desalineación aparecen falsos positivos pequeños;
- depende de umbrales fijos, como `ACLARADO_MIN` y la máscara de nubes por brillo.

Cada vez que un analista confirma o descarta una alerta, deja una etiqueta, y `RevisionAlerta` la guarda con su autor y su fecha.

## Propuesta

1. **Etiquetas.** Exportar las alertas revisadas (recorte antes/después y decisión) como conjunto de datos. Los descartes son ejemplos negativos difíciles: justo lo que la regla confunde.
2. **Evaluación primero.** Fijar un conjunto de evaluación con escenas reales, a partir de los escenarios de `analisis/test_robustez.py` y del par de Sentinel-2, y medir la regla actual: precisión, exhaustividad y área.
3. **Modelo.** Entrenar un modelo de segmentación de cambios, por ejemplo una U-Net siamesa sobre el par de imágenes, y compararlo con la regla **en el mismo conjunto**. Solo reemplaza a la regla si la supera ahí.
4. **Integración.** El modelo entra detrás de la misma interfaz que el detector, `comparar(antes, despues, …) → Resultado`, para que el servicio, las alertas y los informes no cambien. La regla queda como respaldo.

## Por qué no ahora

- Hay muy pocas etiquetas: solo las de la demostración.
- Sin un conjunto de evaluación fijo, no hay cómo saber si un modelo es mejor o solo distinto.
- Entrenar y servir el modelo (GPU, versiones del modelo, latencia) es un proyecto aparte, más grande que el resto del MVP.

## Consecuencias

- La etapa 5 empieza por los datos y la evaluación, no por el modelo.
- Mientras tanto, cada revisión de un analista hace crecer el futuro conjunto de entrenamiento.
