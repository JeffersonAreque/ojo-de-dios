# 0001. Detectar pérdida con ExG sobre RGB, no con NDVI

- **Estado:** aceptada
- **Fecha:** 2026-12 (se registra una decisión tomada al construir el MVP)

## Contexto

La fuente principal son las fotos de dron, y una cámara de dron común solo captura rojo, verde y azul. El NDVI, el índice de vegetación habitual, necesita la banda del infrarrojo cercano. Esa banda solo la tienen las cámaras multiespectrales y los satélites como Sentinel-2.

## Decisión

Se usa el índice **ExG = 2g − r − b**, calculado con las bandas normalizadas, y el umbral de Otsu para separar vegetación de suelo. Además, una zona solo cuenta como pérdida si el suelo **se aclara** (`ACLARADO_MIN = 1.3`). Sin esa condición, el dosel seco o con sombra se confunde con un claro.

## Alternativas

- **NDVI.** Discrimina mejor, pero dejaría fuera las fotos de dron RGB, que son el caso principal del producto.
- **Un modelo entrenado.** No hay etiquetas suficientes todavía. Queda para el [ADR 0004](0004-modelo-de-ia-como-trabajo-futuro.md).

## Consecuencias

- Funciona igual con fotos de dron y con color verdadero de Sentinel-2. Se probó con un par real (ver `docs/ROBUSTEZ.md`).
- Las quemas no se detectan como pérdida, porque oscurecen el suelo en vez de aclararlo. La regla del aclarado también cuesta alguna detección real: en el par de Sentinel-2, 1 zona y 3,4 ha.
- Si algún día hay imágenes con infrarrojo cercano, el NDVI puede entrar como otro índice sin cambiar el resto del flujo.

## Actualización (2026-12-20, N7)

La regla del aclarado se completó con una segunda evidencia, «sin verdor después», que usa un umbral relativo a la escena y exige al menos 0,5 ha. Con ella, los claros de suelo oscuro y la ceniza sintética sí se detectan (ver `docs/ROBUSTEZ.md`). La decisión de fondo (ExG sobre RGB) no cambia. Las quemas reales siguen sin garantía mientras no haya bandas infrarrojas.
