# 0002. Analizar a una resolución de trabajo fija de 1 m/px

- **Estado:** aceptada
- **Fecha:** 2026-12 (etapa 3a)

## Contexto

Los parámetros del detector estaban fijados en píxeles: el desenfoque, la apertura y el cierre morfológicos. Una foto de dron a 5 cm/px y una imagen satelital a 10 m/px daban resultados distintos para el mismo terreno. Además, una foto de dron de gran tamaño hacía lenta la comparación.

## Decisión

Antes de comparar, las dos imágenes se llevan a una **resolución de trabajo de 1 m/px** (`RESOLUCION_TRABAJO_M`). Las imágenes más gruesas, como Sentinel-2, conservan su resolución. Los núcleos se definen en metros y se convierten a píxeles con `nucleo_px`, con un mínimo que los mantiene útiles en imágenes gruesas.

## Alternativas

- **Analizar a la resolución nativa y escalar los núcleos.** Es más preciso en teoría, pero el costo crece con el cuadrado de la resolución, y un ortomosaico de dron lo vuelve inviable dentro de una petición web.
- **Parámetros distintos según la fuente.** Multiplica los casos y no cubre resoluciones intermedias.

## Consecuencias

- La misma escena da el mismo número de zonas a ×1, ×2 y ×3, y con dron a 0,55 m/px. Hay pruebas de invariancia de escala.
- No se detectan claros menores de unos pocos metros. Para vigilancia forestal es aceptable.
- El área se sigue calculando con la georreferencia real, no con la resolución de trabajo.
