# Ojo de Dios: vigilancia forestal con dron e IA

MVP de una plataforma B2B que detecta cambios en la cobertura forestal comparando imágenes aéreas de una misma concesión en dos fechas, y avisa al concesionario con alertas georreferenciadas sobre un mapa.

Piloto: concesiones de ecoturismo en la zona de amortiguamiento de la Reserva Nacional Tambopata (Madre de Dios, Perú).
Curso: Formulación y Evaluación de Proyectos de TI (UNAMAD, 2026).

![Mapa general con la última fecha de análisis, las alertas por gravedad y el límite de la concesión](docs/img/app-inicio.jpg)

| Detalle de una alerta: imágenes antes/después y revisión del analista | Detector sobre un par real de Sentinel-2 (2022 → 2024) |
|---|---|
| ![Detalle de alerta](docs/img/app-detalle-alerta.jpg) | ![Resultado del detector con Sentinel-2](docs/img/sentinel2-la-pampa-2022-2024.jpg) |

**Documentación técnica:**
- [Arquitectura](docs/ARQUITECTURA.md)
- [Decisiones registradas (ADR)](docs/adr/)
- [Robustez del detector](docs/ROBUSTEZ.md), con pruebas sintéticas y con Sentinel-2 real
- [Guía de la exposición](docs/GUIA-EXPOSICION.md): preparación, guion de la demo, mejoras con cifras y 20 preguntas difíciles ([video de 53 s](docs/img/demo/demo-flujo.mp4))
- [Calidad según ISO/IEC 25010](docs/CALIDAD-ISO25010.md): evidencia por característica y vulnerabilidades cerradas con su categoría OWASP
- [Métricas del detector](docs/METRICAS-DETECTOR.md): precisión, recall, F1 e IoU del original y del actual, y qué tendría que superar un modelo de ML
- [Auditoría y estado de cada hallazgo](docs/AUDITORIA.md)
- [De dónde salen las imágenes y sus licencias](docs/IMAGENES-Y-LICENCIAS.md)

## Qué hace (flujo del caso de uso CU-01)

```
Técnico                     Sistema                              Analista                  Concesionario
  │ registra vuelo + imagen   │                                     │                          │
  ├──────────────────────────►│ valida georreferenciación           │                          │
  │                           │ compara con el vuelo anterior (ExG) │                          │
  │                           │ crea alertas "pendientes"  ────────►│ revisa evidencia         │
  │                           │                                     ├─ confirma ──────────────►│ aviso + correo; ve la alerta
  │                           │                                     └─ descarta (no notifica)  │ + historial / Excel
```

| Módulo | Qué incluye |
|---|---|
| Acceso | Login y 3 roles: técnico, analista y concesionario. Cada cliente solo ve los datos de sus concesiones |
| Concesiones | Registro de concesionarias (RUC, plan SaaS) y concesiones con el polígono dibujado en el mapa; el área se calcula sola |
| Vuelos | Registro del vuelo y de su imagen georreferenciada (JPG/PNG con límites, o GeoTIFF que se lee automáticamente) |
| Análisis | Comparación entre dos fechas: índice de verdor ExG, pérdida de vegetación, zonas, área, tipo de cambio y gravedad |
| Alertas | Revisión del analista (confirmar/descartar), aviso al concesionario en el sistema y por correo (RF-08), mapa por gravedad, historial filtrable y exportación a Excel como evidencia |

### Cómo funciona el análisis (`analisis/detector.py`)

1. Recorta las dos imágenes a la zona geográfica que comparten y las lleva a una resolución de trabajo de 1 m/px. Así el resultado no depende de si la imagen es de dron o de satélite ([ADR 0002](docs/adr/0002-resolucion-de-trabajo-1m.md)).
2. Enmascara las **nubes** y los bordes **sin datos**. El porcentaje tapado se informa en el mensaje del análisis.
3. Calcula el índice **ExG = 2g − r − b** (con valores normalizados), alto para la vegetación y bajo para el suelo desnudo. El umbral de Otsu se calcula solo con lo visible ([ADR 0001](docs/adr/0001-exg-en-vez-de-ndvi.md)).
4. Marca como **pérdida** lo que tenía vegetación antes, ya no la tiene **y además se aclaró**. Así, el dosel seco o con sombra no cuenta como pérdida.
5. Limpia el ruido con morfología medida en metros y agrupa la pérdida en zonas.
6. A cada zona le asigna coordenadas, área en m², tipo (*claro*, *posible trocha*, *pérdida extensa*) y gravedad (baja, media o alta).
7. Si las dos fechas caen en temporadas distintas (seca o de lluvias), el análisis lo avisa.

Es procesamiento de imagen real, no simulado. Sus límites están medidos en [docs/ROBUSTEZ.md](docs/ROBUSTEZ.md): por ejemplo, no garantiza detectar quemas reales ni trochas oscuras angostas, y es sensible a desalineaciones de 2 px o más. El modelo de IA entrenado queda como trabajo futuro ([ADR 0004](docs/adr/0004-modelo-de-ia-como-trabajo-futuro.md)).

## Tecnología

- **Backend:** Python 3.12+ y Django 5.2
- **Base de datos:** PostgreSQL 16 (9 tablas propias, ver [docs/base-de-datos.md](docs/base-de-datos.md))
- **Análisis de imagen:** OpenCV y NumPy
- **Interfaz:** plantillas Django, Bootstrap 5 y Leaflet. Las librerías van incluidas en `static/vendor`, así que la app funciona sin internet; solo el mapa base satelital necesita conexión.

### Relación con la arquitectura cloud (Guía N° 4)

El MVP corre como una sola aplicación, pero respeta los tres servicios que propone la arquitectura en AWS. Cada uno puede separarse después sin rediseñar:

| MVP (local) | Producción (AWS, Guía 4) |
|---|---|
| app `vuelos` y carpeta `media/` | API Gateway, URL firmada y S3 |
| app `analisis` (`detector.py`) | SQS, Lambda y SageMaker |
| app `alertas` | DynamoDB y notificaciones |
| app `cuentas` (roles) | Cognito e IAM |
| PostgreSQL | RDS PostgreSQL |

## Instalación en Windows

1. Instala **Python 3.12 o superior** (marca *Add python.exe to PATH*) y **PostgreSQL 16**. Anota la contraseña del usuario `postgres`.
2. Clona el repositorio en una ruta corta para evitar el error de rutas largas, por ejemplo `C:\dev`:
   ```powershell
   cd C:\dev
   git clone <url-del-repo> ojo-de-dios
   cd ojo-de-dios
   ```
3. Crea el entorno virtual e instala las dependencias:
   ```powershell
   py -m venv venv
   venv\Scripts\activate
   pip install -r requirements.lock
   ```
   `requirements.lock` fija la versión exacta y el hash de cada paquete (es lo que usa la CI). `requirements.txt` solo declara los rangos aceptados; tras cambiarlo, regenera el bloqueo con `uv pip compile requirements.txt --universal --python-version 3.12 --generate-hashes -o requirements.lock`.
4. Crea la base de datos (o hazlo desde pgAdmin):
   ```powershell
   psql -U postgres -c "CREATE DATABASE ojodedios;"
   ```
5. Copia `.env.example` como `.env` y escribe tu contraseña en `DB_PASSWORD`. El ejemplo trae `DEBUG=1`, que es lo correcto **solo en tu computadora**: sin `DEBUG=1` el sistema se comporta como en producción y exige una `SECRET_KEY` propia.
6. Crea las tablas y carga los datos de demostración:
   ```powershell
   python manage.py migrate
   python manage.py cargar_demo
   python manage.py runserver
   ```
7. Abre http://127.0.0.1:8000.

| Usuario | Rol | Contraseña |
|---|---|---|
| `tecnico` | Operador de dron | `demo1234` |
| `analista` | Analista forestal | `demo1234` |
| `cliente` | Concesionario | `demo1234` |
| `admin` | Administrador (incluye `/admin`) | Se genera al azar y `cargar_demo` la muestra una sola vez |

`cargar_demo` crea los 4 usuarios ficticios y la empresa ficticia «Bosques de Ejemplo S.A.C.». No crea la concesión: en la demo la registra el administrador y el técnico sube los vuelos desde `concesiones/demo_sentinel2/`. Son **imágenes reales de Sentinel-2** que simulan los vuelos del dron: agosto de 2022, 2023 y 2024, sobre el frente minero de La Pampa. Contienen datos Copernicus Sentinel modificados.

- `cargar_demo --completa` crea también la «Zona de estudio (imágenes reales Sentinel-2)» con sus 3 vuelos.
- `cargar_demo --analizar` además analiza 2022 → 2023.
- `cargar_demo --sintetica` carga la escena sintética que usan las pruebas.

Solo funciona con `DEBUG=1`: en un servidor real se niega a crear usuarios con clave conocida.

**Abrirlo desde el celular (opcional).** Para instalar la app hace falta HTTPS. Se puede usar un túnel temporal de Cloudflare (`cloudflared tunnel --url http://localhost:8000`) agregando `TUNEL_CLOUDFLARE=1` al `.env`. Ten en cuenta que esto publica en internet tu servidor de desarrollo mientras el túnel esté abierto.

**Imágenes de los clientes.** Los archivos de `media/` (imágenes de vuelos, resultados y recortes del comparador) no son públicos: cada descarga pasa por `cuentas/archivos.py`, que aplica la misma regla de visibilidad que las pantallas.

## Con Docker (sin instalar Python ni PostgreSQL)

```powershell
$env:SECRET_KEY = py -c "import secrets; print(secrets.token_urlsafe(50))"
$env:DB_PASSWORD = "elige-una-clave"
docker compose up --build
```

Levanta PostgreSQL, aplica las migraciones y arranca la app con **gunicorn** en http://localhost:8000.

### Probarlo con los 3 roles

En PowerShell, desde la carpeta del proyecto y con Docker Desktop abierto:

```powershell
# 1. Variables (solo para esta terminal)
$env:SECRET_KEY = py -c "import secrets; print(secrets.token_urlsafe(50))"
$env:DB_PASSWORD = "elige-una-clave"

# 2. Levantar todo en segundo plano y esperar a que la app esté sana
docker compose up --build -d
docker compose ps          # "web" debe decir (healthy); tarda menos de un minuto

# 3. Cargar los datos de demostración y el análisis de ejemplo
docker compose run --rm -e DEBUG=1 web python manage.py cargar_demo --analizar   # para la demo en vivo: sin opciones
#    Anota la contraseña del "admin" que imprime: no se vuelve a mostrar.
```

Abre http://localhost:8000 y entra con cada usuario. Contraseña: `demo1234`. Sal con el botón «Salir» antes de cambiar de usuario.

| Usuario | Rol | Qué probar |
|---|---|---|
| `tecnico` | Técnico / operador de dron | *Vuelos* → registrar un vuelo y subir su imagen |
| `analista` | Analista forestal | *Alertas* → abrir una alerta pendiente, comparar «Ver antes / Ver después» y **confirmarla**; *Análisis* → nuevo análisis |
| `cliente` | Concesionario | Antes de que el analista confirme, ve «Todavía está en revisión» y ninguna alerta. Después ve la alerta confirmada, el historial, el Excel y el informe PDF. Si escribe la URL de una alerta pendiente, recibe un 404 |
| `admin` | Administrador | http://localhost:8000/admin/ con la contraseña generada en el paso 3 |

Para apagarlo: `docker compose down`. Los datos se conservan. Para borrarlos también: `docker compose down -v`, que elimina **la base y las imágenes** de este proyecto.

La imagen (`Dockerfile`) instala exactamente `requirements.lock`, corre sin usuario root y sirve los estáticos con **WhiteNoise**: cada archivo lleva el hash de su contenido en el nombre (`mapa.3f2a….js`) y se cachea por un año; al cambiar el archivo cambia la URL, así que nadie se queda con una versión vieja. `docker-compose.yml` es para probar en una computadora: por eso trae `HTTPS=0`. Sin esa variable, fuera de desarrollo el sistema exige HTTPS (cookies seguras, redirección y HSTS); detrás de un proxy que termina el HTTPS hay que agregar `PROXY_HTTPS=1`. Un servidor real necesita además copias de seguridad de la base y de `media/`.

## Pruebas

```powershell
python manage.py test
```

Las pruebas cubren:
- el detector: detecta claros y trochas, no da falsos positivos sin cambios, y aguanta nubes, sombra, bruma, dosel seco y cambios de escala (`analisis/test_robustez.py`);
- la carga de GeoTIFF y el flujo de revisión del analista;
- el **aislamiento entre clientes**: se crean dos concesionarias completas y se comprueba, URL por URL (páginas, reportes PDF, Excel y archivos de `media/`), que ninguna alcanza los datos de la otra;
- la configuración segura (`DEBUG` desactivado por defecto y `SECRET_KEY` obligatoria fuera de desarrollo);
- el límite de intentos de inicio de sesión y el historial de revisiones de alertas;
- que los estáticos llevan hash y que las páginas con sesión no quedan en cachés.

**Calidad (lo mismo que revisa la CI en cada PR):**

```powershell
pip install -r requirements-dev.lock
ruff check .                                   # estilo y errores comunes (reglas en pyproject.toml)
coverage run manage.py test; coverage report   # cobertura mínima: 90 %
pip-audit -r requirements.lock --no-deps --disable-pip   # vulnerabilidades conocidas
python manage.py check --deploy --fail-level WARNING     # configuración de producción
```

Para correrlas sin `DEBUG=1` (como la CI), define antes una `SECRET_KEY` cualquiera en el entorno y ejecuta `python manage.py collectstatic --noinput`: la configuración de producción usa los estáticos con hash.

## Estructura

```
config/        configuración de Django
cuentas/       usuario con rol, permisos y mapa general
concesiones/   concesionarias, concesiones, cálculos geográficos y comando cargar_demo
vuelos/        vuelos e imágenes georreferenciadas (incluye lectura de GeoTIFF)
analisis/      detector de cambios (OpenCV) y servicio que crea las alertas
alertas/       revisión, historial, exportación a Excel
templates/     pantallas
static/        CSS, JS del mapa y librerías locales
docs/          arquitectura, ADR, robustez, auditoría, base de datos, guion de la demo
herramientas/  scripts que no forman parte de la app (p. ej., descargar un par público de Sentinel-2)
```

## Hoja de ruta

- **Etapa 5: modelo de segmentación con IA** ([ADR 0004](docs/adr/0004-modelo-de-ia-como-trabajo-futuro.md)). Primero se arma un conjunto de evaluación con las alertas que revisan los analistas; después se compara un modelo contra el detector actual en ese mismo conjunto.
- Análisis en una cola de tareas, fuera de la petición web (A3 en la auditoría).
- Corregistro de las imágenes antes de compararlas, para tolerar desalineaciones.
- Sincronización offline desde el campamento (cola local y envío por lotes)
- SMS o WhatsApp al confirmar una alerta (hoy: aviso en el sistema y correo, RF-08)
- Reporte PDF por rango de fechas (RF-005)
- Zonas de aprovechamiento y reforestación dentro de la concesión (RF-004)
- Modelo de segmentación entrenado con imágenes etiquetadas de la zona
