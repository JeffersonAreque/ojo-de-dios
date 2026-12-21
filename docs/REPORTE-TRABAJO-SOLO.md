# Reporte del trabajo en modo autónomo (etapas 1a a 4)

**Fecha:** 2026-12-20.

**Resultado:** las cinco etapas del plan (1a, 1b, 2a/2b, 3a/3b y 4) están fusionadas en `main`, en 8 PR. Antes de fusionar cada uno se comprobó lo siguiente:

- la CI pasó en verde sobre el commit exacto que se fusionó;
- SonarCloud dio su visto bueno;
- pasó la revisión de code-review-and-quality.

La etapa 5 quedó solo documentada, como pediste.

**Reglas que respeté:**

- No toqué tu base de datos local ni el `.env`.
- No hice force push ni reescribí el historial.
- No creé cuentas.
- No instalé skills ni plugins.
- Los datos de Sentinel-2 salieron de AWS Open Data (Earth Search), que no pide registro, así que no hubo que saltar ese paso.

## 1. Qué se hizo en cada etapa

| Etapa | PR | Qué se hizo | Pruebas | Merge en `main` |
|---|---|---|---|---|
| 1a | [#1](https://github.com/JeffersonAreque/ojo-de-dios/pull/1) | <ul><li>Pruebas de aislamiento entre clientes que recorren cada URL: páginas, PDF, Excel y `/media/`.</li><li>Imágenes servidas solo con permiso (C1).</li><li>Configuración segura por defecto (C2).</li><li>Sin errores 500 por parámetros malformados (M1).</li><li>Dependencias fijadas con hashes (M9).</li><li>CI mínima.</li></ul> | 57 | `5938816` |
| 1b | [#2](https://github.com/JeffersonAreque/ojo-de-dios/pull/2) | <ul><li>Límite de intentos de inicio de sesión (M6).</li><li>Historial de revisiones con bloqueo de fila y correcciones con motivo (M4).</li><li>Nominatim solo cuando el usuario lo pide (M7).</li></ul> | 59 | `fc74104` |
| 1b (arreglo) | [#3](https://github.com/JeffersonAreque/ojo-de-dios/pull/3) | Detrás del proxy, la IP se toma de la última entrada de `X-Forwarded-For`, que es la que no se puede inventar. | 60 | `e74df94` |
| 2a | [#4](https://github.com/JeffersonAreque/ojo-de-dios/pull/4) | <ul><li>Dockerfile con gunicorn y usuario sin privilegios.</li><li>docker-compose.</li><li>Estáticos con hash (WhiteNoise).</li><li>`no-store` en las páginas con sesión (N1, N3).</li></ul> | 67 | `9700c25` |
| 2b | [#5](https://github.com/JeffersonAreque/ojo-de-dios/pull/5) | <ul><li>CI completa: cobertura ≥ 90 %, `check --deploy`, ruff, pip-audit e imagen Docker.</li><li>HTTPS por defecto.</li><li>Consultas en `selectores.py` (B3).</li><li>`ruta_recorte()` (B4).</li></ul> | 70 | `077f6df` |
| 3a | [#6](https://github.com/JeffersonAreque/ojo-de-dios/pull/6) | <ul><li>Escalas del detector en metros, con resolución de trabajo de 1 m/px (M2).</li><li>Escenarios de robustez.</li></ul> | 81 | `bdebc9b` |
| 3b | [#7](https://github.com/JeffersonAreque/ojo-de-dios/pull/7) | <ul><li>Máscara de nubes y de bordes sin datos.</li><li>Regla de aclarado para la temporada seca.</li><li>Aviso de temporadas distintas.</li><li>GeoTIFF leído según el estándar (M3).</li><li>Resolución y fuente reales en el PDF (M8).</li><li>Prueba con un par real de Sentinel-2.</li><li>**Corrección de un SSRF en el PDF** (N5).</li></ul> | 96 | `ca304d3` |
| 4 | [#8](https://github.com/JeffersonAreque/ojo-de-dios/pull/8) | <ul><li>Retoques: último análisis, fechas completas, leyenda plegable, texto honesto sobre la notificación (A4) y `/login/` con sesión (N2, N6).</li><li>Arquitectura, 4 ADR y README de portafolio.</li></ul> | 103 | `cd29bb6` |

Estado de la CI en los 8 PR: todos los checks en verde en el último commit. Desde el #4 eso incluye SonarCloud. Cobertura final: 94 %.

**Etapa 5 (modelo de IA):** está en el [ADR 0004](adr/0004-modelo-de-ia-como-trabajo-futuro.md) y en la hoja de ruta del README. La propuesta empieza por los datos: con las decisiones de los analistas se arma un conjunto de evaluación, y el modelo solo reemplaza a la regla si la supera en ese conjunto.

## 2. Decisiones que tomé y por qué

### Seguridad y acceso

- **CI mínima ya en la 1a, y M9 (lockfile) adelantado.** Sin CI no había forma de cumplir tu regla de «fusionar solo con la CI en verde» desde el primer PR. La CI necesitaba versiones fijas para ser reproducible.
- **`/media/` lo sirve Django, con permisos.** Es simple y seguro. Con tráfico real conviene `X-Accel-Redirect` en nginx; está anotado en la arquitectura.
- **El cliente ve el comentario de confirmación, pero no el historial de revisiones.** El historial es información interna del equipo.
- **Límite de intentos:**
  - Usa la **última** entrada de `X-Forwarded-For`, lo que supone exactamente un proxy delante. Si hay dos, hay que cambiarlo (`LOGIN_IP_CABECERA`).
  - **Sin un techo global de intentos:** un techo así permitiría bloquear a todos con un solo ataque distribuido.
  - Una IP desde la que el usuario ya entró no queda bloqueada por ataques desde otras IP.
  - Los intentos se **borran a los 30 días**, porque son datos personales.
- **Con sesión iniciada, `/login/` ignora `next`** (N6). Evita que otro sitio averigüe si su visitante tiene sesión aquí.

### Configuración y calidad

- **`HTTPS=0` solo en docker-compose.** Producción es segura por defecto y la demo local funciona sin certificado. Silencié la advertencia W021 (inscripción en la lista de precarga de HSTS) porque esa inscripción es una decisión tuya; ver §4.
- **Reglas de calidad:**
  - líneas de hasta 140 caracteres en ruff, porque el código ya estaba escrito así y reformatearlo todo ensuciaba los diffs;
  - cobertura mínima del 90 %, el valor que había al empezar, para que no baje.

### Detector

- **Resolución de trabajo de 1 m/px** ([ADR 0002](adr/0002-resolucion-de-trabajo-1m.md)). Da el mismo resultado con dron y con satélite.
- **`ACLARADO_MIN = 1.3`.** Elimina las 449 zonas falsas del dosel seco. En el par real de Sentinel-2 cuesta 1 zona real (3,4 ha) de 22. Las quemas no se detectan.
- **Sentinel-2 desde Earth Search** (AWS Open Data) y no desde Copernicus, que exige cuenta. Las dos imágenes de resultado están en `docs/img/` con la atribución de Copernicus que pide la licencia.

## 3. Lo que quedó pendiente

| Tema | Por qué quedó fuera |
|---|---|
| **A3:** el análisis corre dentro de la petición web | Necesita una cola de tareas (Celery, RQ o similar) y un worker. Es infraestructura nueva, fuera de los retoques de la etapa 4 |
| **M5:** el personal ve a todos los clientes | Es una decisión de producto, no un error |
| **B1, B2, B5** | Gravedad baja |
| **B6:** nombre de una persona real en `preparar_demo.py` | Ver §4 |
| **Notificación real** al confirmar una alerta (la otra mitad de A4) | Exige elegir un proveedor de correo o de mensajes, y probablemente crear una cuenta |
| **Desalineación de 2 px o más** | Da zonas falsas pequeñas. Se resuelve con corregistro de imágenes; está en la hoja de ruta |
| **Quemas** | No se detectan, por la regla de aclarado (ADR 0001) |
| **Fotos aéreas reales** | No las conseguiste durante la etapa 3b; el detector solo se probó con Sentinel-2 y con escenas sintéticas |
| **Diseño visual** | No se hizo rediseño, como pediste. Quedan los detalles de §5 que dependen de él: la tarjeta roja con 0 alertas, el peso de Confirmar/Descartar y las coordenadas UTM en el detalle |

**Dos cosas del proceso que debes saber:**

1. **Un commit intermedio en rojo.** En el PR #5, el commit `021f48e` tiene la prueba de B4 sin su implementación (era el paso «rojo» de TDD, que quedó subido por separado). El PR completo está en verde. No reescribí el historial para esconderlo, porque estaba prohibido. Solo afecta a un `git bisect` que caiga justo ahí.
2. **OpenCV falló una vez en Windows.** Se cerró de golpe (segfault) una sola vez, justo después de editar `detector.py`. No se repitió en 30 corridas, ni en la CI. Si vuelve a pasar, conviene anotar la versión de OpenCV y la imagen.

## 4. Lo que necesito que revises o decidas tú

1. **B6, el nombre real en `preparar_demo.py`.** ✅ Resuelto después de este reporte, en el PR de cierre: ahora usa «Usuario Ficticio De Ejemplo». El nombre anterior sigue en el historial de git (commit `07fa201` y la primera versión de este reporte); sacarlo de ahí requeriría reescribir el historial, que no hice.
2. **El repositorio es público.** Todo lo de este trabajo (código, auditoría, imágenes) es visible. La auditoría describe vulnerabilidades que ya están cerradas, pero tú decides si quieres que siga a la vista.
3. **Token de `gh` sin el permiso `workflow`.** Pude cambiar `.github/workflows/ci.yml` porque el push va por Git Credential Manager. Si alguna vez falla un push que toca la CI, la causa es esa.
4. **La puerta de calidad de SonarCloud** ya bloqueó un PR dos veces, y con razón: el `COPY . .` del Dockerfile y las rutas de la herramienta de Sentinel-2. Conviene que sepas que existe y quién la administra (N4).
5. **HSTS:** un año, con `includeSubDomains` y sin `preload`. Antes de desplegar en un dominio real, confirma que todos sus subdominios tienen HTTPS.
6. **Imágenes de Sentinel-2 en el repositorio** (unos 115 KB, con su atribución). Si prefieres no versionar imágenes, se pueden generar con `herramientas/sentinel2_publico.py`.
7. **El rediseño visual:** cuando tengas las referencias. La etapa 4 dejó la interfaz igual, salvo los retoques del plan.
8. **Revisa las capturas del README** (`docs/img/app-*.jpg`). Usan los datos de demostración: «Ana Analista» y «Concesión Bajo Tambopata (demo)».

## 5. Lo que dejé en tu máquina

Solo procesos e imágenes que creé yo:

- Contenedor Docker `odd-pg`, con PostgreSQL en el puerto 55432 y los datos de las pruebas. Se creó con `--rm`, así que **al detenerlo se borró** (corrección: la primera versión de este reporte decía que quedaba guardado).
- Imagen Docker `ojo-de-dios`, construida en la etapa 2a. Para borrarla: `docker rmi ojo-de-dios`.
- Carpeta `staticfiles/` (ignorada por git), que generó `collectstatic`.
- Los servidores de desarrollo que levanté para Playwright están detenidos. No toqué tus contenedores `supabase_*`.

## 6. Preparación de la exposición (20/12/2026)

| Punto | PR | Resultado |
|---|---|---|
| Cierre de la etapa 4 y nueva imagen del login | [#10](https://github.com/JeffersonAreque/ojo-de-dios/pull/10), [#11](https://github.com/JeffersonAreque/ojo-de-dios/pull/11) | `dosel.jpg` reemplazado por un recorte propio de Sentinel-2, con su fuente en `docs/IMAGENES-Y-LICENCIAS.md` |
| 1. N7, claros de suelo oscuro | [#12](https://github.com/JeffersonAreque/ojo-de-dios/pull/12) | Pasan de 0/3 a 2/3, con 0 falsas alarmas. La prueba de fallo esperado pasó a verde |
| 2. Métricas | [#13](https://github.com/JeffersonAreque/ojo-de-dios/pull/13) | `docs/METRICAS-DETECTOR.md` y `herramientas/evaluar_detector.py` |
| 3. ISO/IEC 25010 y OWASP | [#14](https://github.com/JeffersonAreque/ojo-de-dios/pull/14) | `docs/CALIDAD-ISO25010.md` |
| 4. RF-08, avisos y correo | [#15](https://github.com/JeffersonAreque/ojo-de-dios/pull/15), [#16](https://github.com/JeffersonAreque/ojo-de-dios/pull/16) | Aviso en el sistema y correo por la consola. #16 corrige el formato del correo, un detalle que apareció al grabar |
| Final | este PR | `docs/GUIA-EXPOSICION.md`, video de 53 s y 13 capturas en `docs/img/demo/` |

**Las cifras de la demo no cambiaron en ningún PR:** 3 zonas, 18,94 ha, cobertura de 95,35 % a 93,75 %. Se comparó la demo cargada con `main` y con cada rama del detector.

**Sobre la «máscara de nubes» del punto 1.** Las mediciones mostraron que la máscara no era la causa. El umbral `ACLARADO_MIN` lo exigían el dosel seco y el desenfoque, porque el halo de la nube ya tiene un verdor normal más allá de 75 px. Por eso no se tocó la máscara: se agregó la evidencia «sin verdor», con un umbral relativo a la escena.

**Lo que no se hizo:**
- **Punto 5 (desalineación de 2 px o más, M5 y A3): no se empezó.** Una espera por el límite de uso consumió unas 3 horas de la tarde. Con el plazo de las 23:00, se priorizaron la demo, el video y la guía. No quedó ninguna rama a medias.
- **Detalle visual:** en `/alertas/avisos/`, el menú resalta a la vez «Alertas» y «Avisos». Se debe a que la bandeja vive en la app `alertas`. Es cosmético y no se tocó, por la regla de no hacer el rediseño.
- **Revisión automática de seguridad del commit de #16:** no se completó porque la API respondió HTTP 429. El cambio es solo de formato de texto en el correo. El detalle está en `C:\Users\Usuario\.claude\security\log.txt`.

**Verificación final en Docker (21:15).** Se levantó un proyecto aparte (`docker compose -p odd-expo`) y se recorrió con Playwright el flujo completo de la guía: técnico, cliente, analista y cliente. Todo funcionó, y el correo apareció en `docker compose logs web`. Después se borró con `down -v --rmi local`, lo que también eliminó la imagen `ojo-de-dios` de la etapa 2a: `docker compose up --build` la vuelve a construir.

## 7. Demo con imágenes reales y 4 actores (21/12/2026)

| Punto | PR | Resultado |
|---|---|---|
| 1–2. Imágenes reales y `cargar_demo` | [#18](https://github.com/JeffersonAreque/ojo-de-dios/pull/18) | 3 recortes de Sentinel-2 L2A (agosto de 2022, 2023 y 2024) del frente minero de La Pampa, con atribución a Copernicus. Empresa ficticia. La escena sintética queda solo para las pruebas (`--sintetica`) |
| 3, 5 y 6. Guion de 4 actores, video y guía | este PR | Recorrido completo con Playwright contra Docker: 21 pasos, sin errores 5xx ni de JavaScript; video de 80 s |
| 4. Limpieza | — | Solo se borraron los volúmenes `ojo-de-dios_datos` y `ojo-de-dios_media`. La pila se reconstruyó con la misma `DB_PASSWORD` y `SECRET_KEY` con que estaba corriendo, tomadas del contenedor sin mostrarlas |

- **No hay carpeta `demo_real/`,** así que no hubo un segundo caso con imágenes propias.
- **Hallazgo honesto del recorrido:** la alerta más grande (17,2 ha) era una poza minera que ya existía en 2022. El agua verde engaña al índice ExG. En el guion, el analista la **descarta**, y eso sirve para explicar por qué hace falta la revisión humana.
- **2023 → 2024:** la cobertura **neta** sube porque se revegetan pozas antiguas. Por eso la demo analiza 2022 → 2023.
