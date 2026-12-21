# Guía de la exposición

Esta guía es para la persona que hace la **demo en vivo**. Dura unos 8 minutos, sin contar las preguntas.

- **Video del flujo completo:** [`docs/img/demo/demo-flujo.mp4`](img/demo/demo-flujo.mp4), de 53 s. Sirve como respaldo si falla algo en vivo.
- **Capturas de cada paso:** `docs/img/demo/`.

## a) Preparación (la noche anterior y 15 minutos antes)

### 1. Levantar el sistema con Docker

Abre PowerShell en la carpeta del proyecto, con Docker Desktop encendido:

```powershell
$env:SECRET_KEY = py -c "import secrets; print(secrets.token_urlsafe(50))"
$env:DB_PASSWORD = "elige-una-clave"
docker compose down -v                # SOLO si quieres empezar de cero: borra la base de ESTE proyecto
docker compose up --build -d
docker compose ps                     # espera a que "web" diga (healthy)
docker compose run --rm -e DEBUG=1 web python manage.py cargar_demo
```

- **Sin `--analizar`:** en la demo, el técnico ejecuta el análisis en vivo.
- **Contraseña del `admin`:** anótala, porque `cargar_demo` la muestra una sola vez.
- **Los demás usuarios** usan la contraseña `demo1234`.

Deja una **segunda terminal** abierta con los registros del servidor. Ahí se ve el **correo** al concesionario (RF-08):

```powershell
docker compose logs -f web
```

### 2. Tres sesiones a la vez

Las sesiones se guardan en cookies **por perfil de navegador**. Todas las ventanas de incógnito de Chrome comparten una sola sesión, así que usa **tres perfiles distintos**:

| Ventana | Navegador | Usuario |
|---|---|---|
| 1 | Chrome normal | `tecnico` |
| 2 | Chrome en incógnito | `analista` |
| 3 | Edge, o Firefox | `cliente` |

Entra con cada uno en http://localhost:8000 **antes** de empezar. Ordena las ventanas una al lado de otra, o cámbialas con Alt+Tab.

### 3. Lista de control, 15 minutos antes

- [ ] `docker compose ps`: `web` y `db` aparecen como *healthy*.
- [ ] El cliente ve «Las alertas aparecerán aquí después del primer análisis» y 0 alertas confirmadas.
- [ ] La terminal de los registros está visible.
- [ ] El video de respaldo está abierto en otra pestaña.
- [ ] Hay internet para el fondo satelital del mapa. **Sin internet todo funciona igual**: solo falta el fondo, porque las imágenes de los vuelos se sirven desde el propio sistema.

**Cifras que van a salir**, deterministas porque la escena es siempre la misma:

| Cifra | Valor |
|---|---|
| Zonas detectadas | 3 |
| Pérdida detectada | 18,9 ha |
| Cobertura vegetal | de 95,4 % a 93,8 % |
| Alerta 1 | pérdida extensa de 13,55 ha, gravedad alta |
| Alerta 2 | pérdida extensa de 2,84 ha |
| Alerta 3 | posible trocha de 2,54 ha |

## b) Guion de la demo

| # | Ventana | Acción | Qué decir | Captura |
|---|---|---|---|---|
| 1 | — | Pantalla de login | «Plataforma B2B con tres roles: técnico, analista y concesionario. Cada empresa ve solo lo suyo.» | `01-login.png` |
| 2 | técnico | *Análisis* → *Nuevo* → elegir la concesión | «El técnico ya subió los dos vuelos georreferenciados: agosto y octubre. Comparamos las dos fechas.» | `02-tecnico-nuevo-analisis.png` |
| 3 | técnico | *Ejecutar análisis* → resultado | «Índice de verdor, pérdida de vegetación y morfología medida en metros: **3 zonas, 18,9 ha**. Todo queda **pendiente de revisión**: el sistema no acusa solo.» Arrastrar el deslizador antes/después. | `03-tecnico-resultado.png` |
| 4 | cliente | Recargar el mapa | «El concesionario **todavía no ve nada**: dice "Todavía está en revisión".» | `04-cliente-aun-no-ve.png` |
| 5 | analista | *Alertas* (contador 3) → abrir la de 13,55 ha | «El analista compara "Ver antes / Ver después" sobre el mapa.» | `05-analista-pendientes.png`, `06-analista-evidencia.png` |
| 6 | analista | Escribir un comentario → **Confirmar alerta** | «Confirmada. Queda en el historial con autor, fecha y motivo, y se le **avisa** al concesionario.» Mostrar en la terminal el **correo** que se imprimió. | `07-analista-confirma.png` |
| 7 | analista | En la siguiente (2,84 ha), comentario «Sombra de nube» → **Descartar** | «Si es sombra o nube, se descarta: el cliente nunca la verá.» | `08-analista-descarta.png` |
| 8 | cliente | Recargar | Franja amarilla «Tiene 1 alerta nueva…» y contador en *Avisos*. «Aviso dentro del sistema y por correo, sin servicios pagos.» | `09-cliente-aviso.png` |
| 9 | cliente | *Avisos* → abrir la alerta | «Ubicación exacta, área, fecha y quién la validó. El aviso queda leído.» | `10-cliente-bandeja.png`, `11-cliente-alerta.png` |
| 10 | cliente | *Alertas* → **Exportar a Excel** | «Historial exportable como sustento ante ARFFS o SERFOR.» Abrir el `.xlsx`. | `12-cliente-excel.png` |
| 11 | cliente | *Concesiones* → la concesión → **Descargar PDF** → *Resumen ejecutivo* | «Reporte con la fuente y la resolución reales de las imágenes.» Abrir el PDF. | `13-cliente-pdf.png` |
| 12 | (opcional) cliente | Escribir en la URL `/alertas/3/` (la trocha, aún pendiente) | «Una alerta sin confirmar da **404**: ni siquiera se revela que existe.» | — |

**Si algo falla en vivo:**
- **El análisis no responde:** muestra el video de respaldo.
- **Te equivocas de decisión:** el analista puede **corregir** con un motivo. Queda en el historial, y eso también es una buena demostración.

## c) Mejoras desde el expediente, con cifras

El punto de partida es el código del expediente (commit `018a068`), auditado en `docs/AUDITORIA.md`. Todo cambio entró por un PR con la CI en verde: del #1 al #16.

| Aspecto | Expediente | Hoy | Evidencia |
|---|---|---|---|
| Pruebas automáticas | 22 | **126** | `python manage.py test` |
| Cobertura de líneas | 90 %, sin mínimo exigido | **94 %**; la CI exige 90 % | `pyproject.toml`, CI |
| Aislamiento entre clientes | Funcionaba, pero los mutantes sobrevivían | Protegido por pruebas con 2 empresas; los mutantes mueren | `AislamientoEntreClientesTests` |
| Imágenes sin iniciar sesión (C1) | 200 sin cookie | Vista con permisos y UUID: ajeno 404, sin sesión 302 | `cuentas/tests.py` |
| `check --deploy` | 6 advertencias | **0** (la CI falla con cualquier advertencia) | CI |
| Vulnerabilidades cerradas (OWASP) | — | **13** | `docs/CALIDAD-ISO25010.md` |
| Límite de intentos de login | No había | 10 por usuario y 30 por IP cada 15 min | `LimiteDeIntentosTests` |
| Zonas falsas con una nube | **28** (26 ha) | **0** | `docs/METRICAS-DETECTOR.md` |
| Zonas falsas con dosel seco | **453** (133 ha) | **0** | ídem |
| Alertas falsas en los 9 escenarios | **905** | **1** | ídem |
| F1 por píxel, temporada seca con cambios | 0,26 | **0,97** | ídem |
| Sentinel-2 real: pérdidas fuertes según NDVI | 19/19 | 19/19; con la referencia amplia, 14 → **20 de 36** zonas | ídem |
| Claros de suelo oscuro y ceniza | 3/3, pero con las falsas alarmas | 2/3, con 0 falsas alarmas (N7) | `docs/ROBUSTEZ.md` |
| Escala | Parámetros en píxeles | En **metros**: dron, ×3 y satélite dan las mismas zonas | `InvarianciaDeEscalaTests` |
| Revisión del analista | Sin rastro, sin bloqueo | Historial inmutable, `select_for_update` y correcciones con motivo | `HistorialDeRevisionTests` |
| Notificación al concesionario (RF-08) | La interfaz la prometía y no existía | Aviso en el sistema y correo, aislado por usuario | `AvisosAlConcesionarioTests` |
| Despliegue | Solo `runserver` | Docker, gunicorn, usuario sin privilegios, *healthchecks* y CI | `Dockerfile`, `docker-compose.yml` |
| Calidad continua | Nada | CI (pruebas, ruff, pip-audit, imagen) y SonarCloud en cada PR | `.github/workflows/ci.yml` |

**Lo que sigue pendiente, y conviene decirlo antes de que lo pregunten:**
- **A3:** el análisis corre dentro de la petición web, sin una cola de tareas.
- **M5:** el personal ve a todos los clientes.
- **Desalineación:** de 2 px o más, todavía produce zonas falsas chicas.
- **Quemas reales:** no están garantizadas con solo RGB.
- **MFA:** no hay.

Todo está en `docs/AUDITORIA.md`.

## d) 20 preguntas difíciles, con respuesta

### Machine learning, IA y ciencia de datos

**1. ¿Esto es inteligencia artificial?**
No, y lo decimos así. Es **visión por computadora clásica**:
- un índice de verdor (ExG = 2g − r − b);
- un umbral automático de Otsu por imagen;
- reglas físicas: el suelo expuesto se aclara o se queda sin verdor, y las nubes son claras y sin color;
- morfología medida en metros.

Nada se aprende de datos. Lo elegimos porque no tenemos etiquetas, porque cada decisión es explicable ante ARFFS o SERFOR y porque corre en CPU en segundos. El ML es la fase 2 y está definido en `docs/METRICAS-DETECTOR.md` §3 y en el ADR 0004.

**2. ¿Qué precisión tiene?**
Depende de cómo se mida, y por eso damos dos niveles:
- **Escenarios con verdad exacta:** F1 por píxel de 0,97 a 0,98 en la referencia y en la temporada seca. **Cero alertas falsas** con nubes y con dosel seco; el detector original daba 905.
- **Imagen real de Sentinel-2:** encuentra las **19 de 19** pérdidas fuertes según el NDVI. La precisión por píxel es de 0,35 a 0,60, porque los polígonos son más anchos que el núcleo de la pérdida.

No hay verdad de campo: el NDVI es una referencia independiente, no la verdad.

**3. ¿Por qué el F1 medio casi no mejoró (0,81 → 0,80) si dicen que el detector es mejor?**
Porque el F1 por píxel no castiga lo que más le duele al usuario: **la cantidad de alertas falsas**. El original acierta el área en los claros, pero genera 453 zonas falsas con dosel seco y 28 con una nube. Cada zona es una revisión del analista y, si se confirma por error, una acusación injusta al concesionario. Por eso reportamos también métricas **por zona**.

El actual pierde la trocha oscura angosta: es el costo, y está documentado.

**4. ¿Por qué ExG y no NDVI?**
Los drones de los concesionarios son RGB: no tienen banda infrarroja. ExG funciona con cualquier cámara. El NDVI lo usamos como **referencia independiente** para evaluar con Sentinel-2, que sí trae infrarrojo. Ver el ADR 0001.

**5. ¿Cómo eligieron los umbrales? ¿No es sobreajuste a sus escenarios sintéticos?**
Cada umbral sale de una **medición documentada**:
- `ACLARADO_MIN = 1,3`: el dosel seco queda en 1,00–1,02 y la arena, en 1,87 o más.
- La fracción del 10 %: el suelo y la ceniza quedan en ExG ≈ 0,02 y −0,04; el dosel seco, en 0,12.

El riesgo de sobreajuste existe. Por eso validamos en un **par real de Sentinel-2** que no se usó para elegir los umbrales: los dos detectores encuentran las 19 pérdidas fuertes. Con más datos reales, el paso natural es elegir los umbrales con validación cruzada espacial.

**6. ¿Qué pasa con las nubes?**
Se detectan por color: brillo HSV ≥ 210 y saturación ≤ 30, con un margen de 60 m. Esos píxeles **no se analizan**: el sistema informa qué porcentaje de la concesión quedó tapado y lo pinta de celeste. No inventa pérdida donde no ve. Una nube que tapa un claro lo deja sin detectar en esa fecha (recall de 0,28 en ese escenario), y eso es lo correcto.

**7. ¿Detectan quemas?**
Con ceniza sintética, sí: 2 de 3 cambios, gracias a la regla «sin verdor» (N7). Con quemas reales **no lo garantizamos**: en RGB, la ceniza se confunde con agua oscura o con sombra, y el rebrote aparece en semanas. Lo estándar es el índice NBR, que usa infrarrojo cercano y SWIR, y con un dron RGB no se puede calcular. Está en `docs/ROBUSTEZ.md`.

**8. Si hicieran ML, ¿qué modelo y con qué datos?**
- **Modelo:** una red **siamesa** de detección de cambios (FC-Siam-diff, o una U-Net siamesa con un codificador ResNet-18 preentrenado). Recibe el par antes/después y devuelve una máscara de pérdida.
- **Etiquetas:** las decisiones del analista, que ya se guardan con autor y fecha en `RevisionAlerta`. Las confirmadas son positivos y las descartadas son **negativos difíciles**, justo lo que confunde a la regla.
- **Partición:** espacial y temporal, para que los píxeles vecinos no filtren la respuesta.
- **Requisito para reemplazar la regla:** superar su F1 por zona sin aumentar las zonas falsas, y pasar los escenarios de nube y temporada seca con 0 falsas.

**9. ¿Cómo evitan la fuga de datos (*data leakage*) al evaluar?**
Hoy no entrenamos, así que no hay fuga entre entrenamiento y prueba. Los escenarios sintéticos tienen verdad exacta y el par real se evalúa contra el NDVI, una información que el detector **no ve**: trabaja solo con RGB. Para la fase 2, la partición sería por concesión y por año. Una partición al azar por píxel inflaría las métricas por la autocorrelación espacial.

**10. ¿Qué pasa si las dos imágenes no están alineadas?**
Con una desalineación de 2 px o más aparecen **zonas falsas pequeñas** en los bordes: 1 zona de 0,46 ha en el escenario medido. No hay corregistro automático. Es una limitación documentada y es lo siguiente por hacer, con correlación de fase de OpenCV. Mientras tanto, el analista humano filtra esas zonas antes de que el cliente las vea.

### Calidad de software (ISO/IEC 25010), seguridad y Linux

**11. ¿Cómo garantizan que un cliente no vea los datos de otro?**
- Cada consulta pasa por funciones `*_visibles` que filtran por la concesionaria del usuario. Un objeto ajeno da **404**, no 403, para no revelar que existe.
- `AislamientoEntreClientesTests` arma **dos empresas completas** y prueba cada página, el Excel, el PDF y los archivos.
- Lo verificamos con **prueba de mutación**: si se quita el filtro, la prueba falla.
- Los avisos de RF-08 tienen sus propias pruebas de aislamiento.

**12. ¿Qué vulnerabilidades encontraron y cómo las cerraron?**
Trece, con su categoría OWASP (`docs/CALIDAD-ISO25010.md`). Las más graves:
- **C1 (A01):** imágenes accesibles sin iniciar sesión. Ahora pasan por una vista con permisos y tienen nombres UUID.
- **C2 (A05):** `DEBUG` y `SECRET_KEY` inseguros por defecto.
- **N5 (A10, SSRF):** un nombre con `<img src=…>` hacía que el generador de PDF pidiera esa URL.
- **M6 (A07):** sin límite de intentos de inicio de sesión.

Cada una tiene una prueba que la reproduce.

**13. ¿Cómo protegen el login contra fuerza bruta?**
Límite de **10 intentos fallidos por usuario y 30 por IP en 15 minutos**, también en `/admin/`. Detrás de un proxy, la IP se toma de la **última** entrada de `X-Forwarded-For`, la que agrega nuestro proxy: las primeras las escribe el cliente y se pueden inventar. No hay MFA, y lo decimos.

**14. ¿Por qué un aviso de PDF es una vulnerabilidad SSRF?**
ReportLab interpreta etiquetas dentro de sus párrafos. Si una razón social contiene `<img src="http://169.254.169.254/...">`, el **servidor** hace esa petición. En la nube, esa dirección es el servicio de metadatos y puede devolver credenciales. Ahora todo texto de usuario se escapa con `reporte_datos.texto()`, y hay una prueba que reprodujo el pedido antes del arreglo.

**15. ¿Qué cobertura tienen y cómo saben que las pruebas sirven?**
Cobertura del **94 %**, con un mínimo del 90 % que se exige en la CI. La cobertura sola engaña, así que hacemos **prueba de mutación** manual en lo crítico: se introduce un error a propósito (quitar el filtro de aislamiento, no enviar el correo, invertir un umbral) y se comprueba que alguna prueba falla. Si un mutante sobrevive, falta una prueba y la agregamos. En RF-08 sobrevivió uno y se cerró con una prueba nueva.

**16. ¿Cómo se despliega en Linux? ¿Corre como root?**
- Con `docker compose`: la web (gunicorn) y PostgreSQL 16, con *healthchecks*.
- La imagen corre como el usuario **`ojo`, sin privilegios** (`USER ojo` en el Dockerfile).
- Los estáticos los sirve WhiteNoise, con nombres que llevan un hash del contenido.
- Los secretos llegan por variables de entorno: `.env` no está en git y `.env.example` es la plantilla.
- `manage.py check --deploy` pasa sin advertencias: HSTS, redirección a HTTPS, cookies `Secure`.

**17. ¿Qué controles automáticos tiene cada cambio?**
GitHub Actions en cada PR:
- pruebas con PostgreSQL 16 y cobertura mínima del 90 %;
- **ruff** (estilo);
- **pip-audit** (vulnerabilidades conocidas en las dependencias, fijadas con hashes en `requirements.lock`);
- `check --deploy`;
- construcción de la imagen Docker.

Además, **SonarCloud** analiza cada PR. Nada se fusiona sin todo en verde.

**18. ¿Qué pasa si dos analistas revisan la misma alerta a la vez?**
`select_for_update` bloquea la fila: el segundo espera y luego ve que el estado ya cambió, con el mensaje «Otro analista revisó esta alerta». Toda decisión queda en un **historial inmutable**, con autor, fecha y motivo. Para corregir una decisión hay que escribir el motivo. Eso cubre el **no repudio** de la ISO 25010.

**19. ¿Qué características de la ISO 25010 cumplen peor?**
Lo decimos sin rodeos:
- **Eficiencia y capacidad:** el análisis corre dentro de la petición web (A3), sin cola de tareas ni límite de tamaño. Con una imagen enorme, un *worker* queda ocupado.
- **Seguridad:** no hay MFA, y el personal ve a todos los clientes (M5, una decisión de producto pendiente).
- **Accesibilidad:** no hay una auditoría WCAG formal.

Todo está en `docs/AUDITORIA.md` como pendiente, no escondido.

**20. ¿Cómo llega la notificación al concesionario y qué pasa si falla el correo?**
Al confirmar una alerta, dentro de la misma transacción se crea un **aviso** para cada usuario de esa concesionaria: un contador en el menú y una bandeja. El correo se envía **solo si la transacción se guardó** (`on_commit`), un mensaje por destinatario.
- Si el servidor de correo falla, la alerta queda confirmada igual, el aviso dentro del sistema existe y el error se registra. Hay una prueba de esto.
- En la demo, el correo se imprime en la consola. En producción, basta con configurar SMTP por variables de entorno, sin servicios pagos.
