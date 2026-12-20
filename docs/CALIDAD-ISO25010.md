# Calidad del producto según ISO/IEC 25010

Este documento recorre las **9 características** del modelo de calidad del producto de la **ISO/IEC 25010:2023**. Para cada una muestra la evidencia **verificable en el repositorio**: una prueba, una configuración o una medición. También dice lo que falta, con honestidad. Al final están las vulnerabilidades encontradas y cerradas, con su categoría del **OWASP Top 10 (2021)**.

La versión 2023 de la norma agregó **seguridad de uso** (*safety*), renombró usabilidad como **capacidad de interacción** y portabilidad como **flexibilidad**. Se usa esa versión. Para quien conozca la de 2011, cada fila indica la equivalencia.

**Cómo verificarlo.** La CI de GitHub Actions (`.github/workflows/ci.yml`) corre en cada PR:
- pruebas sobre PostgreSQL 16;
- cobertura mínima del 90 % (`pyproject.toml`, `fail_under = 90`);
- **ruff**;
- **pip-audit** sobre `requirements.lock`, que se instala con hashes;
- `manage.py check --deploy`;
- la construcción de la imagen Docker.

Además, **SonarCloud** analiza cada PR. Ningún PR se fusiona sin todo en verde.

| Cifra | Valor |
|---|---|
| Pruebas automáticas | 126 |
| Cobertura de líneas | 94 % |
| Hallazgos de la auditoría con código (C, A, M, B, N) | 31: 25 cerrados, 1 parcial (A6) y 5 pendientes (A3, M5, B1, B2, B5). Ver `docs/AUDITORIA.md` |

## 1. Adecuación funcional (*functional suitability*)

| Subcaracterística | Evidencia | Lo que falta |
|---|---|---|
| Completitud funcional | El flujo completo está probado: el técnico sube imágenes y analiza → el analista confirma o descarta → el concesionario ve, filtra y exporta (Excel y PDF). Lo cubren `alertas/tests.py` y `cuentas/tests.py`. | **A3:** el análisis corre dentro de la petición web, sin una cola de tareas. |
| Corrección funcional | Hay 21 escenarios de robustez del detector con verdad de terreno (`analisis/test_robustez.py`). Las métricas de precisión, recall, F1 e IoU están en `docs/METRICAS-DETECTOR.md`: 0 alertas falsas por nube o temporada seca, frente a las 905 del detector original. Las hectáreas se miden en metros reales (`InvarianciaDeEscalaTests`: imagen ×1, ×3 y de dron dan las mismas zonas). | Desalineación de 2 px o más, trochas oscuras angostas, quemas reales (`docs/ROBUSTEZ.md`). **B1:** una zona que cruza el límite cuenta entera, según su centroide. |
| Pertinencia funcional | **RF-08:** al confirmar una alerta, el concesionario recibe un aviso en el sistema (contador y bandeja) y un correo (A4, `AvisosAlConcesionarioTests`). El PDF toma la resolución y la fuente de la imagen real, no de un texto fijo (M8). | — |

## 2. Eficiencia de desempeño (*performance efficiency*)

| Subcaracterística | Evidencia | Lo que falta |
|---|---|---|
| Comportamiento temporal | El detector trabaja a 1 m/px (ADR 0002): una escena de ~3 km por lado se analiza en segundos en una CPU. Los estáticos tienen nombres con hash y caché de larga duración (WhiteNoise, `EstaticosYCacheTests`). | No hay pruebas de carga. |
| Uso de recursos | Las imágenes grandes se reducen a la resolución de trabajo antes de analizarse. | **A3:** sin límite de tamaño ni cola, una imagen enorme ocupa un *worker* de gunicorn. **B5:** el contador de pendientes hace un `COUNT` en cada página. |
| Capacidad | Los listados filtran en la base de datos, con el ORM, y la exportación recorre solo lo visible para el usuario. | No se midió con miles de alertas. Faltan índices en `estado` (B5). |

## 3. Compatibilidad (*compatibility*)

| Subcaracterística | Evidencia |
|---|---|
| Coexistencia | Todo corre en contenedores (`docker-compose.yml`: web, PostgreSQL y *healthchecks*) sin tocar el sistema anfitrión. |
| Interoperabilidad | Entrada: GeoTIFF estándar. Se leen el amarre, PixelIsPoint/PixelIsArea y la matriz de transformación (M3, `LecturaGeoTiffTests`, verificado con archivos escritos por GDAL). Salida: GeoJSON para el mapa, Excel (`.xlsx`) y PDF para ARFFS/SERFOR. Se probó con Sentinel-2 L2A real (`docs/imagenes-reales.md`). |

## 4. Capacidad de interacción (*interaction capability*; en 2011, usabilidad)

| Subcaracterística | Evidencia | Lo que falta |
|---|---|---|
| Reconocimiento de adecuación y aprendizaje | Cada rol ve solo lo suyo y un mensaje claro de su estado (por ejemplo, «Todavía está en revisión» para el cliente). Guion de demo en `docs/guion-demo.md`. | No se hicieron pruebas con usuarios reales. |
| Protección contra errores del usuario | Corregir una revisión exige un motivo y deja historial (M4). Los parámetros malformados no dan error 500 (M1, `EntradasMalformadasTests`). Los polígonos se validan al registrar una concesión. | **B2:** no se rechazan polígonos que se cruzan a sí mismos. |
| Inclusividad y accesibilidad | Los formularios usan etiquetas de Django, y el comparador y el login tienen atributos `aria-`. | No hay una auditoría WCAG formal. El rediseño visual quedó fuera de alcance por decisión del equipo. |

## 5. Fiabilidad (*reliability*)

| Subcaracterística | Evidencia |
|---|---|
| Ausencia de fallos | 116 pruebas en verde y cobertura mínima del 90 %. Se usó **prueba de mutación** manual en lo crítico: si se quita el aislamiento entre clientes, el filtro del Excel o el permiso de archivos, falla al menos una prueba (A1). |
| Disponibilidad | *Healthchecks* de Docker para la web y la base de datos; gunicorn como servidor WSGI (A5). |
| Tolerancia a fallos | Si la nube tapa una zona, el detector no afirma nada sobre ella: la informa como «tapada». Las zonas sin datos (*nodata*) se excluyen. Si una imagen no trae georreferencia ni se completan sus cuatro límites, se rechaza con un mensaje en lugar de adivinar (`vuelos/forms.py`). Las imágenes rotadas también se rechazan (M3). |
| Recuperabilidad | Los datos viven en PostgreSQL, en un volumen de Docker. Las revisiones tienen historial inmutable (M4). Si el servidor de correo falla, la confirmación y el aviso dentro del sistema se guardan igual y el error queda registrado (RF-08). |

## 6. Seguridad (*security*)

| Subcaracterística | Evidencia |
|---|---|
| Confidencialidad | Los avisos de RF-08 son por usuario y se filtran también por `alertas_visibles`; cada correo va a un solo destinatario. Aislamiento por concesionaria en cada consulta, mediante funciones `*_visibles` en los `selectores.py`. `AislamientoEntreClientesTests` usa dos empresas completas: lo ajeno da 404. Los archivos se sirven por una vista con permisos y nombres UUID (C1). Las páginas con sesión salen con `Cache-Control: no-store` (N3). |
| Integridad | CSRF de Django; consultas siempre mediante el ORM (sin SQL armado a mano); `select_for_update` al revisar (M4); todo texto de usuario se escapa en el PDF (N5). |
| No repudio | `RevisionAlerta` guarda quién confirmó, descartó o corrigió, cuándo y por qué. Es inmutable. |
| Responsabilidad | Los roles separan funciones: el técnico analiza, el analista decide, el cliente consulta. Se prueba con 403/404 en cada vista. |
| Autenticidad | Límite de intentos de inicio de sesión: por usuario y por IP, también en `/admin/` (M6). Detrás de un proxy se toma la última IP de `X-Forwarded-For`, la única que el cliente no puede inventar. Validadores de contraseña de Django. |
| Resistencia | `check --deploy` sin advertencias en producción: HSTS, redirección a HTTPS, cookies `Secure`, `SECRET_KEY` obligatoria (C2). La CI audita las dependencias (pip-audit), fijadas con hashes (M9). El contenedor corre como usuario sin privilegios (`USER ojo`). |

**Lo que falta:**
- MFA para el administrador.
- **M5:** el personal (técnico y analista) ve a todos los clientes. Es una decisión de producto pendiente.
- El historial de git conserva el nombre real que se quitó del código (B6). No se reescribió, por decisión del dueño del repositorio.

## 7. Mantenibilidad (*maintainability*)

| Subcaracterística | Evidencia |
|---|---|
| Modularidad | Apps de Django separadas: cuentas, concesiones, vuelos, análisis, alertas. Las consultas viven en `selectores.py`, y ninguna app importa las vistas de otra (B3). El detector es una función pura: `comparar(antes, despues) → Resultado`. |
| Reusabilidad | `ruta_recorte()` es la única fuente de las rutas de recortes (B4, prueba de contrato). Las métricas viven en un módulo propio y reutilizable (`analisis/metricas.py`). |
| Analizabilidad | Estilo con **ruff** en la CI y análisis de **SonarCloud** en cada PR. Hay 4 ADR (`docs/adr/`) que explican por qué se usa ExG y no NDVI, por qué 1 m/px, por qué sin PostGIS y por qué el ML es fase 2. Cada parámetro del detector documenta su medición. |
| Modificabilidad | Los parámetros del detector están en metros, no en píxeles (M2), así que sirven igual para dron y satélite. |
| Capacidad de prueba | Las pruebas son rápidas (~40 s), con escenas sintéticas deterministas y verdad de terreno exacta. Se corren con `python manage.py test`. |

## 8. Flexibilidad (*flexibility*; en 2011, portabilidad)

| Subcaracterística | Evidencia |
|---|---|
| Adaptabilidad | Cada fuente (dron o Sentinel-2) usa la misma lógica, gracias a los parámetros en metros. La configuración llega por variables de entorno (12-factor). |
| Escalabilidad | La web no guarda estado (las sesiones van en la base de datos), así que puede tener varias réplicas. El límite real es A3. |
| Instalabilidad | `docker compose up` levanta todo. La imagen se construye en la CI. La guía con los 3 roles está en el README. |
| Reemplazabilidad | El detector cumple una interfaz que un modelo de ML podría implementar sin tocar el resto (ADR 0004). |

## 9. Seguridad de uso (*safety*, nueva en 2023)

En este sistema, el daño posible es **acusar a un concesionario de deforestar sin razón** o **no avisar de una pérdida real**.

| Subcaracterística | Evidencia |
|---|---|
| Restricción operativa | **Ninguna alerta llega al cliente sin que un humano la confirme.** El cliente no ve las alertas pendientes ni las descartadas: prueba de 404 y flujo de la demo. |
| Identificación de riesgos | Los límites del detector están medidos y publicados (`docs/ROBUSTEZ.md`, `docs/METRICAS-DETECTOR.md`). El PDF indica la fuente y la resolución reales. |
| A prueba de fallos | Si hay nubes, el sistema dice «no se puede afirmar» y marca la zona en celeste, en lugar de inventar una pérdida. |
| Advertencia de peligro | Cada alerta muestra su gravedad (alta, media o baja) y su tipo de cambio. |

## Vulnerabilidades encontradas y cerradas (OWASP Top 10, 2021)

| # | Vulnerabilidad | OWASP | Cómo se cerró | Prueba |
|---|---|---|---|---|
| C1 | Imágenes y resultados accesibles **sin iniciar sesión** en `/media/` | **A01 Pérdida de control de acceso** | Una vista sirve los archivos tras revisar permisos; los nombres son UUID | `cuentas/tests.py`: propio 200, ajeno 404, sin sesión 302 |
| A1 | Aislamiento entre concesionarias **sin pruebas** (los mutantes sobrevivían) | A01 | Pruebas con dos empresas completas | `AislamientoEntreClientesTests`; los 3 mutantes mueren |
| C2 | `DEBUG=True` y `SECRET_KEY` por defecto; credenciales de demo de superusuario | **A05 Configuración de seguridad incorrecta** | Sin valores por defecto inseguros; la demo solo funciona en desarrollo; `check --deploy` limpio | `ConfiguracionSeguraTests`, `DemoSoloEnDesarrolloTests` |
| M1 | Error 500 (traza interna) con parámetros malformados | A05 | Validación de parámetros en los filtros | `EntradasMalformadasTests` |
| N3 | Páginas con sesión guardadas en caché | **A04 Diseño inseguro** / A05 | `Cache-Control: no-store, private` | `EstaticosYCacheTests` |
| M6 | Sin límite de intentos de inicio de sesión | **A07 Fallas de identificación y autenticación** | Límite por usuario y por IP, también en `/admin/` | `LimiteDeIntentosTests` |
| — | Con varios proxies, la IP del límite se podía falsificar con `X-Forwarded-For` | A07 | Se toma la última entrada, la que agrega el proxy propio | `cuentas/tests.py`, con `LOGIN_IP_CABECERA` (PR #3) |
| N6 | `/login/?next=` revelaba a otro sitio si el visitante tenía sesión | **A01** (fuga de información) | Con sesión, el login ignora `next` | `test_con_sesion_iniciada_el_login_ignora_next` |
| N5 | **Inyección de marcado en el PDF**: un nombre con `<img src='http://…'/>` hacía que el servidor pidiera esa URL | **A10 Falsificación de solicitudes del lado del servidor (SSRF)** y **A03 Inyección** | Todo texto de usuario pasa por `reporte_datos.texto()`; nombre de archivo saneado | Pruebas de N5 en `alertas/tests.py` |
| M9 | Dependencias sin fijar | **A06 Componentes vulnerables y desactualizados** | `requirements.lock` con hashes y **pip-audit** en la CI | Paso «Estilo y dependencias» de la CI |
| M4 | Revisiones sin rastro: se podían cambiar sin huella | **A09 Fallas de registro y monitoreo** | Historial inmutable con autor, fecha y motivo | `HistorialDeRevisionTests` |
| M7 | Coordenadas de los clientes enviadas a Nominatim en cada movimiento del mapa | A04 (privacidad) | Solo se consulta si el usuario pulsa «¿Qué lugar es?» | Medido en el navegador: 0 peticiones al mover el mapa (no hay pruebas de JS) |
| N4 | La CI tenía un YAML inválido y GitHub no corría las pruebas, aunque el PR se veía en verde | **A08 Fallas de integridad de software y datos** (proceso) | YAML corregido; el ayudante de PR espera la CI del commit exacto | La CI corre en cada PR (#1–#13) |

**Abiertas, a la vista:**
- **M5:** el personal ve a todos los clientes (A01). Es una decisión de producto.
- **A3:** el análisis corre dentro de la petición web, sin límite de tamaño. Hay riesgo de negación de servicio con imágenes enormes.
- No hay MFA.
- Detalle en `docs/AUDITORIA.md`.
