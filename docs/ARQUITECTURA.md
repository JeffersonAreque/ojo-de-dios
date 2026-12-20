# Arquitectura

Este documento describe cómo está construido Ojo de Dios hoy. Las decisiones con alternativas reales están en [`docs/adr/`](adr/).

## Vista general

Es un monolito Django con cinco apps. Todas comparten una base PostgreSQL y una carpeta `media/` para las imágenes.

```
                  ┌─────────────────────── navegador (Bootstrap + Leaflet, PWA) ───────────────────────┐
                  │                                                                                     │
                  ▼                                                                                     │
  gunicorn ──► Django ──► cuentas      login, roles, límite de intentos, mapa general, /media/ protegido│
                     ├──► concesiones  concesionarias, polígonos (JSON), informes PDF                   │
                     ├──► vuelos       vuelos e imágenes georreferenciadas (GeoTIFF / límites manuales) │
                     ├──► analisis     servicio ─► detector (OpenCV/NumPy) ─► alertas pendientes        │
                     └──► alertas      revisión del analista, historial, Excel                         │
                                │                                                                       │
                     PostgreSQL 16 (7 tablas)          media/ (imágenes, recortes antes/después) ◄──────┘
```

## Flujo principal (CU-01)

1. El **técnico** registra un vuelo y su imagen. `vuelos/georef.py` lee la georreferencia del GeoTIFF según el estándar: píxel de amarre, PixelIsPoint y matriz de transformación. Las imágenes rotadas se rechazan.
2. Un **analista** pide comparar dos imágenes de la misma concesión. `analisis/servicio.py` recorta ambas a la zona que comparten y llama al detector:
   - `analisis/detector.py` lleva las imágenes a la resolución de trabajo de 1 m/px;
   - enmascara las nubes y los bordes sin datos;
   - calcula el índice ExG con el umbral de Otsu, aplicado solo a lo visible;
   - exige que el suelo se aclare;
   - limpia el ruido con morfología medida en metros;
   - agrupa la pérdida en zonas, con área, tipo y gravedad.
3. Con esas zonas, el servicio crea **alertas pendientes** y guarda los recortes antes/después que usa el comparador. Si las fechas caen en temporadas distintas, el mensaje del análisis lo avisa, junto con el porcentaje tapado por nubes.
4. El analista **confirma o descarta** cada alerta. Cada decisión queda en `RevisionAlerta`, y la alerta se bloquea por fila para que dos analistas no decidan a la vez.
5. El **concesionario** ve solo las alertas confirmadas de sus concesiones, en el mapa, el historial, el Excel y el informe PDF. No se le envía ningún aviso: lo ve cuando entra al sistema.

## Aislamiento entre clientes

Es la regla más importante del sistema. Ningún concesionario puede alcanzar datos de otro.

- **Una sola puerta.** Toda consulta pasa por `cuentas/permisos.py:concesiones_visibles(usuario)` y por los selectores de cada app (`alertas/selectores.py`, `analisis/selectores.py`, `vuelos/selectores.py`). Las vistas no filtran por su cuenta.
- **Archivos.** Los de `media/` no se sirven como estáticos. `cuentas/archivos.py` deduce de la ruta a qué concesión pertenece cada archivo y aplica la misma regla.
- **Pruebas.** Se crean dos concesionarias completas y se recorre cada URL: páginas, PDF, Excel y archivos. Si una vista nueva olvida filtrar, la prueba falla.

## Seguridad

| Tema | Cómo se resuelve |
|---|---|
| Configuración | `DEBUG` apagado por defecto. Sin `SECRET_KEY` no arranca. HTTPS, cookies seguras y HSTS por defecto en producción. `check --deploy` en la CI |
| Fuerza bruta | `cuentas/acceso.py` limita los intentos por usuario canónico y por IP. Una IP conocida no queda bloqueada por un ataque desde otra |
| Cachés | Las páginas con sesión salen con `no-store` (`cuentas/middleware.py`). Los estáticos llevan hash y son inmutables (WhiteNoise) |
| Informes PDF | Todo texto de usuario pasa por `reporte_datos.texto()`, porque ReportLab interpreta marcado (`<img src>` sería SSRF) |
| Dependencias | Lockfiles con hash (`--require-hashes`) y `pip-audit` en la CI |

## Despliegue

- **Imagen Docker** (`Dockerfile`): Python 3.12 slim, instalación solo desde el lockfile con hashes, usuario sin privilegios y gunicorn con 3 workers.
- **`docker-compose.yml`**: levanta la base, la migración y la web, cada uno con su healthcheck. Para la demo local pone `HTTPS=0`.
- **`/media/`** lo sirve Django, para poder verificar permisos. Con tráfico real conviene un `X-Accel-Redirect` de nginx.

## Calidad

La CI (`.github/workflows/ci.yml`) corre en cada PR:

- migraciones pendientes;
- `collectstatic`;
- `check --deploy`;
- las pruebas con un piso de cobertura del 90 %;
- `ruff`;
- `pip-audit`;
- la construcción de la imagen Docker.

SonarCloud agrega su propia puerta de calidad.

## Límites conocidos

- **El análisis corre dentro de la petición web** (A3 en la auditoría). Con imágenes grandes conviene una cola de tareas.
- **El personal ve a todos los clientes** (M5). Es correcto para un equipo pequeño, pero no sirve si hay analistas externos.
- **El detector es una regla, no un modelo entrenado.** Lo que cubre y lo que no está en [ROBUSTEZ.md](ROBUSTEZ.md).
