# Auditoría técnica: Ojo de Dios

- **Fecha:** 20/12/2026
- **Versión auditada:** `018a068` (rama `main`, sin cambios locales)
- **Alcance:** todo el repositorio (unas 4 200 líneas propias, sin contar `static/vendor`).
- **Método:** lectura completa del código Python, de las plantillas clave y del JS propio, y además ejecución real:
  - la suite de pruebas con cobertura, sobre PostgreSQL 16;
  - sondas de seguridad y pruebas de mutación en memoria;
  - pruebas de robustez del detector;
  - revisión en navegador, en escritorio y en celular.

Durante la auditoría no se modificó ningún archivo del proyecto. Las sondas y los datos temporales se crearon fuera del repositorio.

---

## Resumen ejecutivo

Para ser un MVP académico, el sistema está **bien organizado y es más cuidadoso que el promedio**:

- las apps están separadas por dominio;
- la visibilidad por cliente está centralizada;
- no hay XSS;
- se usan transacciones y claves foráneas `PROTECT`;
- los comandos de limpieza tienen vista previa.

Las pruebas pasan: **22 de 22**, con **90 % de cobertura de líneas**.

Para producción, el problema está en lo que **no se ve**:

1. **Las imágenes de los clientes son públicas.** Cualquiera las descarga sin iniciar sesión, y sus URL son predecibles. Esto se verificó.
2. **El aislamiento entre clientes funciona, pero ninguna prueba lo protege.** Se eliminó el filtro en memoria y las 22 pruebas siguieron en verde.
3. **El detector da falsos positivos masivos con nubes y con el cambio de estación.** En las pruebas: 28 zonas falsas por una sola nube y 453 por un dosel "seco". Todo eso cae sobre el analista.
4. **No existe nada para desplegar:** ni CI, ni Docker, ni `STATIC_ROOT`, ni servidor WSGI, ni logs. Los valores por defecto son inseguros: `DEBUG` activado y una clave conocida.

| Gravedad | Cantidad |
|---|---|
| Crítica | 2 |
| Alta | 6 |
| Media | 9 |
| Baja | 7 |

---

## Estado de los hallazgos

Cada etapa del plan de mejora actualiza esta tabla. Un hallazgo se marca como cerrado solo cuando una prueba del repositorio lo protege.

| Hallazgo | Estado | Dónde se cerró | Qué lo protege |
|---|---|---|---|
| C1 Archivos públicos | ✅ Cerrado | Etapa 1a | `cuentas/tests.py`: archivos propios 200, ajenos 404, sin sesión 302 al login |
| C2 Valores inseguros por defecto | ✅ Cerrado | Etapa 1a | `ConfiguracionSeguraTests` y `DemoSoloEnDesarrolloTests` |
| A1 Aislamiento sin pruebas | ✅ Cerrado | Etapa 1a | `AislamientoEntreClientesTests`, con 2 concesionarias completas. Los 3 mutantes (sin aislamiento, Excel sin filtro, archivos sin permiso) ahora mueren |
| M1 Error 500 con parámetros malformados | ✅ Cerrado | Etapa 1a | `EntradasMalformadasTests` |
| M9 Dependencias sin fijar | ✅ Cerrado (adelantado) | Etapa 1a | `requirements.lock` con hashes; la CI instala con `--require-hashes --only-binary :all:` |
| M6 Autenticación débil (límite de intentos) | ✅ Cerrado | Etapa 1b | `LimiteDeIntentosTests`: límite por usuario y por IP, también en `/admin/login/`. MFA queda fuera de alcance |
| M4 Revisión sin rastro ni bloqueo | ✅ Cerrado | Etapa 1b | `HistorialDeRevisionTests`: historial inmutable, `select_for_update` y correcciones con motivo |
| M7 Ubicaciones enviadas a terceros | ✅ Cerrado | Etapa 1b | Medido en el navegador: 0 peticiones a Nominatim al abrir o mover el mapa; 1 solo al pulsar «¿Qué lugar es?» (no hay pruebas automáticas de JavaScript) |
| N1 Versiones de scripts a mano | ✅ Cerrado | Etapa 2a | `EstaticosYCacheTests`: nombres con hash de contenido (WhiteNoise + manifiesto) y versión del service worker derivada de ellos |
| N3 Copias viejas en caché | ✅ Cerrado | Etapa 2a | Las páginas con sesión salen con `Cache-Control: no-store, private` |
| §6 Contenedores y servidor de aplicación | ✅ Cerrado (sin worker) | Etapa 2a | `Dockerfile` (gunicorn, usuario sin privilegios), `docker-compose.yml` (PostgreSQL, migraciones, app) y job de CI que construye la imagen. La cola para análisis (A3) sigue pendiente |
| B3 Consultas en `views.py` importadas entre apps | ✅ Cerrado | Etapa 2b | `selectores.py` en alertas, análisis y vuelos; `alertas/mapa.py` para el GeoJSON. Ninguna app importa vistas de otra |
| B4 Ruta de recortes construida a mano | ✅ Cerrado | Etapa 2b | `ruta_recorte()` en el comparador, usada por el PDF, la vista de archivos y `preparar_demo`; prueba de contrato `RutaDeRecortesTests` |
| B7 Sin linter | ✅ Cerrado | Etapa 2b | ruff con reglas explícitas en `pyproject.toml` (líneas de 140), en la CI |
| §6 Configuración (`check --deploy`) | ✅ Cerrado | Etapa 2b | 0 advertencias: HSTS, redirección SSL y cookies seguras por defecto fuera de desarrollo; `HTTPS=0` solo a propósito. Se silencia W021 (inscripción HSTS preload, decisión del dueño del dominio) |
| §6 CI | ✅ Cerrado | Etapa 2b | Pruebas con cobertura mínima del 90 %, `check --deploy`, migraciones, ruff, pip-audit e imagen Docker |
| M2 Parámetros en píxeles | ✅ Cerrado | Etapa 3a | Escalas en metros y resolución de trabajo de 1 m; `InvarianciaDeEscalaTests` (×1, ×3 y dron dan las mismas zonas) |
| §4 Robustez del detector | ✅ Cerrado (con límites documentados) | Etapas 3a y 3b | Máscara de nubes, regla de aclarado (temporada seca), exclusión de bordes sin datos y aviso de temporadas distintas. Nube: de 28 zonas falsas a 0; dosel seco: de 449 a 0. Probado con un par real de Sentinel-2 (`docs/ROBUSTEZ.md`). La desalineación de 2 px o más queda fuera de lo garantizado |
| M3 Lectura incompleta del GeoTIFF | ✅ Cerrado | Etapa 3b | `LecturaGeoTiffTests`: amarre en cualquier píxel, PixelIsPoint, matriz sin rotación; las imágenes rotadas se rechazan. Verificado con GeoTIFF reales escritos por GDAL |
| M8 El PDF afirmaba "Sentinel-2, 10 m" | ✅ Cerrado | Etapa 3b | La resolución sale de la georreferencia y la fuente, de lo registrado en el vuelo |
| A2 Falsos positivos con nubes y estación | ✅ Cerrado (con límites documentados) | Etapas 3a y 3b | Es la fila §4. La desalineación de 2 px o más sigue dando zonas falsas pequeñas: se documenta y queda fuera de lo garantizado |
| A5 No se puede desplegar | ✅ Cerrado | Etapas 2a y 2b | Las filas §6: Docker, gunicorn, estáticos, `check --deploy` y CI |
| A6 La cobertura no prueba lo que importa | ⚠️ Parcial | Etapas 1a a 4 | La cobertura mínima del 90 % está en la CI y el aislamiento lo protege `AislamientoEntreClientesTests`. Vistas: alertas 58 → 94 %, análisis 62 → 82 %, concesiones 67 → 73 %, cuentas 74 → 100 %. `concesiones/geo.py` sigue en 70 % |
| A4 Promesa de una notificación inexistente | ✅ Cerrado (RF-08) | Etapa 4 y exposición | `AvisosAlConcesionarioTests`: al confirmar, aviso en el sistema (contador y bandeja) y correo después de guardar (`on_commit`). Aislado por usuario y empresa; un correo que falla no impide confirmar. En desarrollo el correo sale por la consola; en producción, por SMTP con variables de entorno |
| §5 «Sin alertas» ambiguo para el cliente | ✅ Cerrado | Etapa 4 | `RetoquesDeInterfazTests`: último análisis con sus fechas, «todavía no se analizó» y «sigue en revisión» sin revelar cuántas zonas (RF-003) |
| §5 Botones antes/después solo con el año | ✅ Cerrado | Etapa 4 | `test_los_botones_antes_despues_muestran_la_fecha_completa` |
| §5 Leyenda que tapa el mapa en el celular | ✅ Cerrado | Etapa 4 | Leyenda plegable (`<details>`), cerrada por debajo de 768 px. Verificado en Playwright a 390 px (no hay pruebas automáticas de JavaScript) |
| §6 Documentación | ✅ Cerrado | Etapa 4 | `docs/ARQUITECTURA.md`, 4 ADR en `docs/adr/` y README con capturas y hoja de ruta |
| A3 Análisis dentro de la petición web | ❌ Pendiente | Fuera del plan | Necesita una cola de tareas (ver la hoja de ruta del README) |
| M5 El personal ve a todos los clientes | ❌ Pendiente | Fuera del plan | Es una decisión de producto: hay que definir si existen analistas por cliente |
| B1, B2, B5 | ❌ Pendientes | Fuera del plan | Son de gravedad baja |
| B6 Nombre de una persona real en `preparar_demo.py` | ✅ Cerrado (el historial conserva el nombre) | Cierre de la etapa 4 | `test_preparar_demo_usa_un_nombre_claramente_ficticio`. En el árbol actual no queda ningún nombre real. Sigue en el historial de git: commit `07fa201` y la primera versión del reporte |
| Resto de §5 y §6 | ❌ Pendiente | Rediseño o fuera del plan | La tarjeta roja con 0 alertas, el peso de Confirmar/Descartar, las coordenadas UTM en el detalle, el almacenamiento, la observabilidad y los respaldos |

**Corrección a M7:** el letrero que consultaba Nominatim solo existía en la pantalla *Nueva concesión*, que usa el analista, no en todos los mapas como decía la primera versión de esta auditoría.

**Nota sobre C1:** los archivos nuevos se guardan con nombres aleatorios (UUID). Los archivos que ya existían conservan su nombre, pero también pasan por la vista con permisos, así que ya no son públicos.

### Hallazgos nuevos encontrados durante las etapas

| # | Hallazgo | Gravedad | Estado |
|---|---|---|---|
| N1 | Los scripts se versionan a mano (`mapa.js?v=7`). Si alguien olvida subir el número, los usuarios siguen ejecutando el código anterior. Ocurrió en la etapa 1b. | Media | ✅ Cerrado en la etapa 2a |
| N2 | Un usuario con sesión iniciada que abre `/login/` ve una página vacía en lugar de ser redirigido. | Baja | ✅ Cerrado en la etapa 4. Con sesión, `/login/` lleva al inicio e ignora `next`; ver N6 |
| N3 | En la prueba de M7, el navegador mostró la página vieja hasta que se desregistró el service worker. No se pudo reproducir de forma concluyente: falta revisar las cabeceras de caché de las páginas con sesión. | Media (sin confirmar) | ✅ Cerrado en la etapa 2a: la causa era el service worker, que servía `/static/` desde su caché con una versión fija |
| N5 | **Inyección de marcado en el PDF.** ReportLab interpreta etiquetas en sus `Paragraph`. Un nombre de concesión, una razón social o una fuente de vuelo con `<img src='http://…'/>` hacía que el servidor pidiera esa URL (SSRF), y un `<` suelto rompía el informe. Lo señaló la revisión de seguridad automática del PR #7; la prueba reprodujo el pedido a la URL. | Alta | ✅ Cerrado en la etapa 3b. Todo texto de usuario pasa por `reporte_datos.texto()`, y el nombre del archivo PDF se limita a caracteres seguros |
| N6 | Al resolver N2 con `redirect_authenticated_user=True`, `/login/?next=<imagen>` redirigía a la imagen solo si había sesión. Otro sitio podía saber si su visitante tenía sesión aquí; la documentación de Django lo advierte. Lo encontró la revisión del PR #8 antes de fusionar. | Baja | ✅ Cerrado en la etapa 4 (`test_con_sesion_iniciada_el_login_ignora_next`) |
| N7 | **Regresión de la etapa 3b: claros de suelo oscuro.** La regla del aclarado (`ACLARADO_MIN = 1.3`) no detecta un claro cuyo suelo nuevo quede a menos de ~1,5 veces el brillo del bosque, como un rozo, suelo húmedo o una quema; el detector original sí los veía. Bajar el umbral devuelve las falsas alarmas del halo de las nubes. No afecta a la minería de La Pampa, que deja arena clara: en el par real de Sentinel-2 no se perdió ninguna zona. | Alta | ✅ Cerrado en lo principal. La evidencia «sin verdor» tiene un umbral relativo a la escena y un mínimo de 0,5 ha: los claros oscuros pasan de 0/3 a 2/3 y la ceniza sintética se detecta, sin falsas alarmas por nube ni dosel seco. Siguen sin detectarse las trochas oscuras angostas. Las quemas reales no están garantizadas con solo RGB (`docs/ROBUSTEZ.md`) |
| N4 | SonarCloud estaba instalado en el repositorio, pero no lo documentaba ningún archivo del proyecto. La primera versión de la CI escondía un YAML inválido: GitHub no ejecutaba las pruebas y el resumen del PR igual se veía en verde. | Proceso | Corregido: antes de fusionar se verifica la ejecución del commit exacto |

---

## Hallazgos ordenados por gravedad

Leyenda: **[V]** verificado ejecutando · **[C]** confirmado leyendo el código · **[I]** inferido, falta medirlo.

### 🔴 Críticos

#### C1. Imágenes, resultados y comparaciones accesibles sin iniciar sesión [V]

- **Dónde:** `config/urls.py:28`, con `static(settings.MEDIA_URL, ...)`.
- **Prueba:** con el servidor tal como se usa en la demo (`DEBUG=1`), las siguientes rutas responden **200** a una petición **sin cookie de sesión**:
  - `/media/analisis/analisis_1.png` (1,4 MB);
  - `/media/vuelos/2026/12/demo_20261012.png`.
- **Por qué es grave:**
  - los nombres son secuenciales (`analisis_<pk>.png`, `analisis/comparar/<pk>_antes.jpg`), así que se pueden recorrer uno por uno;
  - el aislamiento por concesionario se cumple en las páginas, pero no en los archivos;
  - con el túnel de Cloudflare que propone `settings.py`, esto queda expuesto a internet.
- **El otro lado del problema:** con `DEBUG=0`, Django no sirve `/media/` en absoluto y las imágenes simplemente no cargan. **Hoy no existe una forma correcta de servir estos archivos.**
- **Solución:** servir los archivos desde una vista que revise permisos con las mismas funciones `*_visibles`. En producción, delegar al servidor web (`X-Accel-Redirect`) o usar URL firmadas de S3, que es lo que propone la Guía 4. Además, usar nombres no adivinables (UUID).

#### C2. Valores inseguros por defecto y credenciales de demo de superusuario [V]

- **Dónde:** `config/settings.py:9-16` y `cargar_demo.py:20,45`.
- **Qué pasa:**
  - si falta `.env`, la app arranca con `DEBUG=True` y con una `SECRET_KEY` que está escrita en el repositorio;
  - en modo DEBUG se aceptan todos los `*.trycloudflare.com`;
  - `cargar_demo` crea un **superusuario `admin` con la contraseña `demo1234`**, y el comando imprime esa contraseña.
- **Resultado:** una demo publicada por túnel muestra páginas de depuración. Se verificó que `/no-existe/` revela la configuración de URL y la línea "DEBUG = True". Además, cualquiera que haya leído el README puede entrar como administrador.
- **Por si acaso:** el historial de git **no** contiene `.env` ni secretos reales. Eso se revisó.
- **Solución:**
  - que `DEBUG` sea falso por defecto;
  - que la app no arranque sin `SECRET_KEY` cuando DEBUG está desactivado;
  - que `cargar_demo` se niegue a correr fuera de DEBUG;
  - que el usuario `admin` de demo no sea superusuario o tenga una contraseña aleatoria.

### 🟠 Altos

#### A1. El aislamiento entre concesionarios no tiene pruebas que lo protejan [V]

- **Lo que sí funciona hoy:** el aislamiento es correcto. Las sondas crearon una segunda concesionaria y su usuario recibió **404** en concesión, reporte PDF, vuelo, análisis y alerta ajenos. Además:
  - el historial filtrado por una concesión ajena devolvió 0 filas;
  - un concesionario sin empresa asignada no ve nada.
- **El problema:** dos pruebas de mutación sobrevivieron. En ambas las 22 pruebas siguieron en verde:
  - se reemplazó `concesiones_visibles` por "devolver todas las concesiones";
  - se hizo que el Excel exportara las alertas de todos los clientes.
- **Por qué pasa:** los datos de prueba tienen **un solo cliente**, así que un cambio futuro puede romper el aislamiento sin que nada lo avise.
- **Solución:**
  - fixtures con al menos dos concesionarias;
  - una prueba parametrizada que recorra **todas** las URL con un usuario ajeno;
  - una prueba del Excel.

#### A2. El detector da falsos positivos masivos con nubes, estación y desalineación [V]

Ver la sección 4. Sobre una escena **sin ningún cambio real**:

- una sola nube produce **28 zonas falsas (25 ha)**;
- un dosel ligeramente más rojo, como en la estación seca, produce **453 zonas (119 ha)**;
- una desalineación de 4 px (unos 14 m) produce **3 zonas (4,1 ha)**.

El analista revisa alerta por alerta, así que su cola de revisión se vuelve inmanejable y el modelo de negocio deja de escalar.

#### A3. El análisis corre dentro de la petición web y sin límite de tamaño [C][I]

- **Dónde:** `analisis/views.py:35` llama a `ejecutar_analisis` de forma sincrónica.
- **Qué pasa:**
  - `_leer` decodifica la imagen completa antes de reducirla;
  - `comparador.py` vuelve a decodificar las dos imágenes la primera vez que se abre un análisis.
- **Consecuencias:**
  - Pillow rechaza las imágenes de más de unos 179 Mpx con el mensaje genérico "imagen no válida". Un ortomosaico real de dron (por ejemplo, 20 000 × 20 000 px) **no se puede subir**.
  - Entre 89 y 179 Mpx, la imagen sí se acepta, y cada una ocupa unos 0,5 GB en memoria dentro del proceso web. Esto provoca tiempos de espera agotados y caídas por falta de memoria.
- **Pendiente:** esto se dedujo leyendo el código y no se midió.
- **Solución:** una cola de tareas (Celery/RQ, o SQS + Lambda como en la Guía 4), un estado "en proceso" y teselado o reducción de resolución al recibir la imagen.

#### A4. La interfaz promete una notificación que no existe [V]

- **Dónde:** `templates/alertas/detalle.html:39` y `alertas/views.py:82`.
- **Qué pasa:** la pantalla dice "se confirma y **se notifica al concesionario**", pero en todo el código no hay correo, SMS, push ni WhatsApp (se buscó `send_mail`, `EMAIL_` y `notific`). El cliente solo se entera si entra a la app.
- **Por qué importa:** para un producto de *alerta temprana* es una brecha funcional, no solo de texto.

#### A5. No se puede desplegar tal como está [V]

Ver la sección 6. Lo principal:

- no hay `STATIC_ROOT`, así que `collectstatic` falla;
- no hay servidor WSGI declarado;
- no hay Docker ni CI;
- no hay configuración de logs;
- no hay una forma de servir `/media/`;
- `manage.py check --deploy` da **6 advertencias**: HSTS, SSL redirect, SECRET_KEY débil, cookies sin `Secure` y DEBUG.

#### A6. Las cifras de cobertura no prueban lo que más importa [V]

- **La cifra:** 90 % de las líneas, pero las vistas quedan muy por debajo:
  - `alertas/views.py`: 58 %
  - `analisis/views.py`: 62 %
  - `concesiones/views.py`: 67 %
  - `cuentas/views.py`: 74 %
  - `concesiones/geo.py`: 70 %
- **Lo que ninguna prueba ejecuta:**
  - la página de inicio;
  - la exportación a Excel y los filtros del historial;
  - el registro de una concesión y la validación del polígono;
  - la ejecución de un análisis **desde la vista**;
  - los casos límite de georreferenciación.
- **Por qué el número engaña:** la cobertura sube porque los comandos de demo y el PDF recorren mucho código, aunque casi no comprueban nada.

### 🟡 Medios

| # | Hallazgo | Evidencia |
|---|---|---|
| M1 | **Error 500 con parámetros malformados.** `?concesion=abc` tumba `/vuelos/`, `/analisis/nuevo/` y `/alertas/`, porque se filtra un campo entero con texto. | [V] sonda |
| M2 | **Los parámetros del detector están en píxeles, no en metros.** El blur de 5×5 y la morfología de 3×3 y 7×7 equivalen a 15–35 cm en un dron, pero a 30–70 m en Sentinel-2. El mismo código se comporta de forma distinta según la fuente, y nada impide comparar dron contra satélite. | [C] `detector.py:168,186-187`; `analisis/forms.py` |
| M3 | **Lectura incompleta del GeoTIFF.** Ignora el píxel de amarre (`amarre[0..1]`), la convención PixelIsPoint/PixelIsArea (medio píxel de error), la rotación y el CRS. Adivina si está en grados mirando el rango de valores. | [C] `vuelos/georef.py:29-38` |
| M4 | **La revisión del analista no deja rastro ni admite corrección.** No hay historial de cambios. Una confirmación equivocada solo se puede corregir desde el admin, sin dejar huella. No hay bloqueo, así que dos analistas pueden revisar a la vez. | [V] la segunda decisión se ignora con un aviso; [C] `alertas/models.py:58` |
| M5 | **Los técnicos y analistas ven todas las concesiones de todos los clientes.** No existe una asignación de personal a clientes. El analista también registra concesionarias, que es una función comercial. Puede ser intencional; hay que decidirlo. | [C] `cuentas/permisos.py:23-28` |
| M6 | **Autenticación débil.** No hay límite de intentos de inicio de sesión ni bloqueo. Solo se valida la longitud mínima de la contraseña. No hay MFA para el administrador. | [C] `settings.py:76-78` |
| M7 | **Se envían a terceros las ubicaciones de los clientes.** En *Nueva concesión*, el geocodificador inverso de Nominatim recibe las coordenadas del centro del mapa cada vez que se mueve, con 1 s de espera. Eso incumple su política de uso en producción y revela a un tercero dónde están las concesiones. | [C] `static/js/mapa.js:197,208` |
| M8 | **El PDF técnico dice "Sentinel-2 L2A, 10 m por píxel" para cualquier imagen satelital.** Es un documento que se entrega a ARFFS/SERFOR, así que los metadatos deben salir de la imagen real. | [C] `reporte_datos.py:162-163` |
| M9 | **Dependencias sin fijar.** `requirements.txt` solo usa rangos y no hay archivo de bloqueo. En esta auditoría se instaló OpenCV 5.1 y NumPy 2.5, versiones mayores que pueden no ser las del autor. El README pide Python 3.12+, pero el equipo tiene 3.14 por defecto. | [V] |

### ⚪ Bajos

| # | Hallazgo |
|---|---|
| B1 | `dentro_concesion` solo mira el centroide. Una zona que cruza el límite queda entera "dentro" o entera "fuera", y eso altera las hectáreas del informe. |
| B2 | `validar_poligono` no rechaza polígonos que se cruzan a sí mismos ni de área cero, y el área se calcularía mal. |
| B3 | Funciones de selección viven en `views.py` y otras apps las importan (`alertas.views.alertas_visibles`, `vuelos.views.vuelos_visibles`). Hay funciones "privadas" de `analisis.servicio` (`_leer`, `_limites`) que se usan desde otros módulos. |
| B4 | `reporte.py` lee los recortes del comparador construyendo la ruta a mano (`analisis/comparar/{pk}_antes.jpg`). Es un acoplamiento oculto: si cambia la caché, se rompe el PDF. |
| B5 | El context processor `pendientes` hace una consulta `COUNT` en cada página para analistas y técnicos. Hoy no se nota; con muchos datos, conviene un índice en `estado`. |
| B6 | `preparar_demo.py` contiene el nombre completo de una persona real. Si el repositorio es o será público, conviene sacarlo del código. |
| B7 | No hay linter, formateador ni pre-commit configurados. |

---

## 1. Arquitectura y calidad del código

**Fortalezas:**

- Cinco apps con fronteras claras: `cuentas`, `concesiones`, `vuelos`, `analisis` y `alertas`.
- El README explica cómo se corresponde cada app con la arquitectura AWS de la Guía 4.
- Las reglas de visibilidad están **centralizadas** en las funciones `concesiones_visibles`, `alertas_visibles`, etc. Toda vista de detalle usa `get_object_or_404(<queryset visible>, pk=...)`, que es el patrón correcto y por eso el aislamiento funciona.
- El detector (`detector.py`) es puro: recibe arreglos y devuelve un resultado, sin depender de Django. Eso permite probarlo de forma aislada.
- El contenido del PDF (`reporte_datos.py`) está separado de su diseño (`reporte.py`).
- Se usan `transaction.atomic`, claves foráneas `PROTECT` y una validación que impide repetir un análisis.
- Los nombres en español son consistentes y los comentarios explican el *porqué*.

**Debilidades:**

- La lógica de dominio está repartida entre `views.py` y `servicio.py`. Falta una capa explícita de *selectores* (consultas por usuario) y *servicios* (acciones). Ver B3.
- El servicio de análisis mezcla tres responsabilidades: decodificar la imagen, detectar y guardar. Eso impide moverlo a una cola de tareas sin reescribirlo (A3).
- No hay ni un registro de log en todo el código. Cuando falla un análisis en producción, solo queda el texto guardado en `Analisis.mensaje`.
- No hay anotaciones de tipos ni un contrato explícito para los polígonos: el formato `[[lon, lat], ...]` es una convención repetida en cinco lugares.

## 2. Seguridad

**Bien resuelto:**

- XSS: los datos pasan a JS con `json_script` y los popups usan `esc()`.
- CSRF activo, incluida la salida de sesión por POST.
- Cabeceras activas: `X-Frame-Options: DENY`, `nosniff` y `Referrer-Policy`.
- No hay SQL escrito a mano.
- Hay escala de privilegios: el concesionario recibe 403 al intentar revisar y el técnico también.
- Las subidas se validan con Pillow (`ImageField`) y los GeoTIFF se convierten a PNG.

**Hallazgos:** C1, C2, A1, M4, M5, M6, M7 y B6.

**Pendiente de revisar en una segunda pasada:**

- un límite de tamaño de subida en el servidor web;
- un análisis de dependencias con `pip-audit`, que no se ejecutó;
- una política CSP: hoy no existe, y el mapa carga recursos de Esri, EOX, OSM y Nominatim.

## 3. Pruebas

**Ejecución:** `manage.py test` sobre PostgreSQL 16, con Python 3.12.14 y Django 5.2.20. Resultado: **22 pruebas, todas pasan, en 13,4 s.**

Las migraciones están al día (`makemigrations --check`: sin cambios).

**Qué cubren:**

| Archivo | Pruebas | Tema |
|---|---|---|
| `analisis/tests.py` | 6 | Detector con imágenes sintéticas (3 cambios detectados, cero si no hay cambio, coordenadas, imágenes sin zona común) y geometría |
| `vuelos/tests.py` | 2 | GeoTIFF que se lee solo y rechazo de una imagen fuera de la concesión |
| `alertas/tests.py` | 14 | Flujo CU-01 completo, permisos por rol, comparador, PDF, panel del negocio, demo y PWA |

**Cobertura:** 90 % de las líneas en total. Las vistas son el punto débil (A6).

**Calidad de las pruebas:**

- Las 14 pruebas de alertas comparten un solo `setUpTestData`, que ejecuta `cargar_demo --analizar`. Son pruebas de punta a punta disfrazadas de unitarias: lentas, y cuando una falla es difícil saber por qué.
- Las pruebas del detector usan **una sola semilla sintética**. No hay imágenes reales de referencia, así que no se puede medir la precisión y la sensibilidad reales.
- Hay dos mutaciones que sobreviven (A1).
- No hay pruebas de los casos de error: 500, imágenes corruptas o polígonos inválidos.

## 4. El algoritmo de detección (ExG + Otsu + morfología)

**¿Es correcto?** Sí, como línea base, y está bien implementado:

- ExG con cromaticidad normalizada (`2g − r − b`) y un +1 para evitar dividir entre cero;
- un umbral de Otsu **por imagen**, con un tope razonable para escenas casi todas de bosque;
- pérdida = vegetación antes y no después;
- apertura pequeña (no borra trochas) y cierre más grande (une fragmentos);
- área calculada en metros con una proyección local.

El comentario de que "es la línea base contra la que se comparará la IA de la fase 2" es honesto y correcto.

**Pruebas de robustez.** Se aplicaron sobre la escena sintética, de 3,3 km y unos 3,6 m por píxel:

| Escenario (sin ningún cambio real, salvo la referencia) | Zonas detectadas | Área falsa |
|---|---|---|
| Referencia (3 cambios reales) | 3 | 16,66 ha |
| Sin cambios | 0 | 0 |
| Desalineada 1 px (~4 m) | 0 | 0 |
| Desalineada 2 px (~7 m) | 1 | 0,67 ha |
| Desalineada 4 px (~14 m) | 3 | 4,10 ha |
| **Una nube blanca (radio ~250 m)** | **28** | **25,24 ha** |
| Sombra de nube (35 % del brillo) | 0 | 0 |
| Escena entera 50 % más oscura | 0 | 0 |
| Bruma del 40 % | 0 | 0 |
| **Dosel "seco" (más rojo, estación seca)** | **453** | **118,82 ha** |
| Cambio real tapado por una nube | 3 | 38,61 ha (el área se infla) |

**Lectura de los resultados:**

- **Sombras, oscuridad y bruma:** el método las aguanta bien. Como ExG usa proporciones de color y no brillo, un oscurecimiento uniforme no le afecta, y Otsu por imagen se adapta a la bruma (el umbral bajó de 0,188 a 0,071). La advertencia es que las sombras reales no son uniformes: en píxeles muy oscuros la proporción de color se vuelve ruidosa, y las sombras de copas cambian con la hora del vuelo. Esto falta medirlo con imágenes reales.
- **Nubes:** este es el punto débil más importante. No hay máscara de nubes. Para Sentinel-2 existe la banda de clasificación de escena (SCL) del producto L2A; para dron, se puede detectar el blanco saturado.
- **Estaciones:** este es el problema más grave. En Madre de Dios, la estación seca (junio a septiembre) y la floración cambian el color del dosel sin que se pierda bosque. Comparar una fecha de lluvias contra una seca dispara falsos positivos. Hay que comparar fechas de la misma estación o usar índices menos sensibles, como NDVI si hay infrarrojo cercano: el "DJI Mavic 3 Multispectral" de la demo sí lo tiene, y en Sentinel-2 son las bandas B8/B4.
- **Corregistro:** no existe, el sistema confía en los límites declarados. Un dron sin RTK tiene de 2 a 5 m de error, y eso ya basta para que aparezcan zonas falsas en los bordes del río y de los claros que ya existían. El río Tambopata además cambia de cauce con el tiempo.
- **Otras limitaciones:**
  - no detecta recuperación de bosque;
  - no da una medida de confianza por zona;
  - una trocha se marca como "posible" solo por su alargamiento, aunque mida hectáreas;
  - los parámetros dependen de la resolución (M2);
  - el área mínima de 300 m² equivale a 3 píxeles en Sentinel-2, el mínimo absoluto.

**Recomendación:** antes de la IA de la fase 2, armar un **conjunto de evaluación con imágenes reales etiquetadas** (verdaderos y falsos positivos de alertas ya revisadas) y medir precisión y sensibilidad. Las decisiones de los analistas ya son etiquetas gratuitas.

## 5. Experiencia de uso y diseño

**Revisado en el navegador:** login; mapa general del analista (escritorio, 1036 px); detalle de alerta con revisión (analista); mapa general del cliente (celular, 390 px).

**No revisado visualmente en esta pasada:** vuelos, análisis, lista y detalle de concesión, historial, PDF y panel del negocio. Se revisaron sus vistas en el código, pero no su diseño.

**Impresión general:**

- La identidad es coherente: tema oscuro tipo "visor", tipografía Barlow incluida en el repositorio y una jerarquía clara.
- La navegación es lateral en escritorio y con barra inferior en el celular.
- Accesibilidad básica bien cubierta: `lang="es"`, todas las imágenes con `alt`, ningún botón ni enlace sin nombre accesible.
- La app funciona sin internet salvo el mapa base, y se puede instalar como PWA.

**Hallazgos por pantalla:**

| Pantalla | Hallazgo |
|---|---|
| Mapa general (cliente) | Si no hay alertas, solo dice "Sin alertas por ahora". **El cliente no puede distinguir "todo está bien" de "nadie ha analizado nada".** Falta "último análisis: fecha" y "próxima imagen: fecha". |
| Mapa general (cliente) | La tarjeta "0 Alertas confirmadas" usa el acento rojo de alarma aunque el valor sea 0. El texto "(0 de gravedad alta)" se parte en dos líneas. |
| Mapa general (celular) | La leyenda ocupa cerca de un tercio del mapa y no se puede plegar. El buscador corta su texto de ayuda ("Lugar o coordenad…"). |
| Detalle de alerta | Los botones "Ver antes (2026)" y "Ver después (2026)" muestran solo el año. Si las dos fechas son del mismo año, el botón no dice nada útil; debería mostrar la fecha completa. |
| Detalle de alerta | El texto promete "se notifica al concesionario" (A4). "Confirmar" y "Descartar" tienen casi el mismo peso visual, en una decisión que no se puede deshacer (M4): falta pedir confirmación o permitir deshacer. |
| Detalle de alerta | Las coordenadas se muestran en decimal, pero el PDF usa UTM, que es lo que usan las brigadas en campo. Conviene mostrar las dos. |
| Errores | `?concesion=abc` muestra un 500 en lugar de ignorar el filtro (M1). |

## 6. Lo que falta para producción

| Área | Estado | Qué falta |
|---|---|---|
| CI | ✅ Etapa 2b: pruebas + cobertura ≥ 90 %, `check --deploy`, migraciones, ruff, pip-audit e imagen | Un flujo de GitHub Actions con PostgreSQL: pruebas, cobertura mínima, `check --deploy`, `makemigrations --check`, linter y `pip-audit` |
| Contenedores | ✅ Etapa 2a (falta el worker) | `Dockerfile` (Python fijo y librerías de OpenCV) y `docker-compose` con app, PostgreSQL y un worker |
| Servidor de aplicación | ✅ Etapa 2a: gunicorn + WhiteNoise; `/media/` lo sirve Django con permisos (en producción real, `X-Accel-Redirect`) | gunicorn o uvicorn, `STATIC_ROOT` + WhiteNoise o servidor web, y una forma segura de servir `/media/` (C1) |
| Configuración | ✅ Etapas 1a y 2b (`check --deploy` sin advertencias) | Configuración por entorno con valores seguros por defecto (C2) y las 6 advertencias de `check --deploy` resueltas |
| Tareas en segundo plano | ❌ | Una cola para los análisis (A3) |
| Almacenamiento | ❌ | Imágenes en S3 o similar con URL firmadas; hoy están en disco local, sin respaldo |
| Observabilidad | ❌ | Logs estructurados, seguimiento de errores (Sentry o similar), un endpoint de salud y métricas de análisis (duración y zonas por análisis) |
| Respaldos | ❌ | Copias de PostgreSQL y de las imágenes, con una restauración probada |
| Dependencias | ✅ Etapa 1a | Versiones fijas y archivo de bloqueo (M9) |
| Documentación | ✅ Etapa 4: arquitectura, ADR y README de portafolio. Falta la guía de operación | Hay un buen README (solo para Windows), un modelo de datos, el guion de la demo y una guía de imágenes. Faltan: documento de arquitectura, decisiones registradas (ADR) como "por qué ExG y no NDVI" o "por qué no PostGIS", guía de despliegue y operación, y política de datos y privacidad |
| Notificaciones | ❌ | Correo, WhatsApp o push al confirmar una alerta (A4) |

---

## Herramientas y skills usadas en cada parte

Las skills `/code-review` y `/security-review` revisan **un diff o una rama con cambios pendientes**. Este repositorio no tenía cambios, así que no aplicaban a una auditoría de un sistema heredado completo. La auditoría se hizo con revisión directa y con experimentos reales.

| Parte | Qué se usó |
|---|---|
| 1. Arquitectura y calidad | Skill **`agent-skills:code-review-and-quality`** (sus 5 ejes y su paso de "verificar la verificación"), más lectura completa del código |
| 2. Seguridad | El eje de seguridad de `code-review-and-quality`, `manage.py check --deploy`, sondas propias con el cliente de pruebas de Django contra PostgreSQL en Docker, y `curl` sin sesión contra el servidor. El plugin **security-guidance** funciona como hook al *editar* archivos; como no se editó código, no llegó a activarse. |
| 3. Pruebas | `manage.py test` + `coverage.py` sobre PostgreSQL 16 (Docker). Pruebas de mutación en memoria siguiendo el paso 2 de `code-review-and-quality`. |
| 4. Algoritmo | Lectura de `detector.py` y un script de robustez propio, con 11 escenarios sobre la imagen sintética del proyecto |
| 5. Experiencia de uso | **Playwright MCP** (navegador real, escritorio y 390 px) y comprobaciones de accesibilidad básicas desde el DOM |
| 6. Producción | `check --deploy`, `makemigrations --check` y revisión de lo que hay (y lo que falta) en el repositorio |
| Siguiente paso | Skill **`agent-skills:interview-me`**, antes de proponer un plan |

Los artefactos temporales (entorno virtual, sondas y base de datos) quedaron fuera del repositorio. El contenedor de PostgreSQL y el servidor de prueba se detuvieron.
