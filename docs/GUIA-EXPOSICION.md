# Guía de la exposición

Esta guía es para la persona que hace la **demo en vivo** con los **4 actores**: administrador, técnico, analista y concesionario. Todas las imágenes son **reales**.

- **Video de respaldo, con el flujo completo:** [`docs/img/demo/demo-flujo.mp4`](img/demo/demo-flujo.mp4) (82 s, con el diseño de diciembre).
- **Capturas de cada paso:** `docs/img/demo/`.

## Cómo decirlo con honestidad

> «Usamos **imágenes satelitales reales que simulan los vuelos del dron**: tres tomas de Sentinel-2, de la Agencia Espacial Europea (programa Copernicus), en color verdadero y de agosto de 2022, 2023 y 2024. Muestran el frente minero de La Pampa, en Madre de Dios. La concesión y su titular, "Bosques de Ejemplo S.A.C.", son **ficticios**. La pérdida de bosque, en cambio, es real.»

- **Resolución:** el satélite toma 10 m por píxel; un dron, unos centímetros. El detector trabaja en metros, así que el mismo código sirve para las dos fuentes.
- **Atribución, en pantalla y en el informe:** «Contiene datos Copernicus Sentinel modificados». El detalle está en `concesiones/demo_sentinel2/LEEME.md`.

## a) Preparación

### 1. Levantar el sistema con Docker (base limpia)

Abre PowerShell en la carpeta del proyecto, con Docker Desktop encendido. **Usa siempre la misma `DB_PASSWORD`**: la base se crea con la primera que uses.

```powershell
$env:SECRET_KEY = py -c "import secrets; print(secrets.token_urlsafe(50))"
$env:DB_PASSWORD = "tu-clave-de-siempre"
docker compose up --build -d
docker compose ps                     # espera a que "web" diga (healthy)
docker compose run --rm -e DEBUG=1 web python manage.py cargar_demo
```

`cargar_demo`, **sin opciones**, crea solo los 4 usuarios y la empresa ficticia. La concesión y los vuelos **se crean en vivo**.
- **Contraseña del `admin`:** anótala, porque se muestra una sola vez.
- **Los demás usuarios** usan `demo1234`.

**Para empezar de cero otra vez:**

```powershell
docker compose down
docker volume rm ojo-de-dios_datos ojo-de-dios_media
```

Después repite los pasos de arriba. Esto borra solo los datos de **este** proyecto.

**Plan B,** si no hay tiempo de hacerlo en vivo: `cargar_demo --completa` deja la concesión y los 3 vuelos ya creados. `cargar_demo --analizar` deja además el análisis hecho.

Deja una **segunda terminal** abierta con `docker compose logs -f web`. Ahí aparece el **correo** al concesionario cuando el analista confirma.

### 2. Cuatro sesiones a la vez

Las sesiones se guardan **por perfil de navegador**: todas las ventanas de incógnito de Chrome comparten una sola. Usa cuatro perfiles distintos:

| Ventana | Navegador | Usuario |
|---|---|---|
| 1 | Chrome normal | `admin` |
| 2 | Chrome en incógnito | `tecnico` |
| 3 | Edge normal | `analista` |
| 4 | Edge InPrivate (o Firefox) | `cliente` |

Entra con cada uno en http://localhost:8000 **antes** de empezar.

### 3. Archivos que va a subir el técnico

Están en `concesiones/demo_sentinel2/`, dentro de la carpeta del proyecto:
- `sentinel2_2022-08-24.tif`
- `sentinel2_2023-08-29.tif`
- `sentinel2_2024-08-13.tif`, opcional, para mostrar que la minería siguió avanzando.

Son GeoTIFF: el sistema lee solo los límites geográficos.

### 4. Lista de control, 15 minutos antes

- [ ] `docker compose ps`: `web` y `db` aparecen como *healthy*.
- [ ] Las 4 sesiones están abiertas. El cliente ve 0 alertas y «Las alertas aparecerán aquí después del primer análisis».
- [ ] La terminal de los registros está visible.
- [ ] El video de respaldo está abierto.
- [ ] Hay internet para el fondo satelital del mapa. Sin internet todo funciona igual: solo falta el fondo, porque las imágenes de los vuelos se sirven desde el propio sistema.

### Cifras que van a salir

Son aproximadas, porque el polígono se dibuja a mano. Se midieron con el mismo polígono del video:

| Cifra | Valor |
|---|---|
| Área de la concesión | ~623 ha |
| Análisis 2022 → 2023 | **32 zonas**, **66,6 ha** de pérdida (concesión + 500 m de perímetro) |
| Cobertura vegetal | de **79,4 %** a **73,2 %** |
| Alerta más grande (17,2 ha) | En 2022 **ya era una poza minera** con agua verde, y el índice de verdor la confundió con vegetación. **Se descarta.** |
| Siguiente alerta (9,3 ha) | **Bosque en 2022 → arena minera en 2023.** **Se confirma.** |

## b) Guion con los 4 actores

| # | Actor | Acción | Qué decir | Captura |
|---|---|---|---|---|
| 1 | — | Pantalla de login | «Plataforma B2B con 4 actores. Cada empresa ve solo lo suyo.» | `01-login.jpg` |
| 2 | admin | *Concesiones* → *Nueva concesión*: elegir «Bosques de Ejemplo S.A.C. (empresa ficticia)», nombre «Zona de estudio (imágenes reales Sentinel-2)» y código | «El administrador registra la concesión del cliente.» | `02-admin-nueva-concesion.jpg` |
| 3 | admin | Acercar el mapa al sur del centro, sobre las manchas claras de la minería. Herramienta **polígono**: 5 clics alrededor del borde norte del frente minero y clic en el primer punto | «Se dibuja el límite y **el área se calcula sola**: unas 620 ha.» | `03-admin-poligono.jpg` |
| 4 | admin | **Guardar concesión** | — | `04-admin-concesion-creada.jpg` |
| 5 | técnico | *Vuelos* → *Nuevo vuelo*: concesión, fecha 24/08/2022, fuente «Imagen satelital», archivo `sentinel2_2022-08-24.tif` | «Cada vuelo trae su imagen georreferenciada. **Los límites se leen solos del GeoTIFF.**» | `05`–`06` |
| 6 | técnico | Igual con el 29/08/2023 | — | `07-tecnico-vuelo-2023.jpg` |
| 7 | técnico | *Análisis* → *Nuevo* → la concesión → **Ejecutar análisis**. El formulario propone las dos fechas | «Índice de verdor, pérdida y zonas: **32 zonas y 66,6 ha**. Todo queda **pendiente**: el sistema no acusa solo.» Arrastrar el deslizador 2022/2023. | `08`–`09` |
| 8 | cliente | Recargar | «El concesionario **todavía no ve nada**.» | `10-cliente-aun-no-ve.jpg` |
| 9 | analista | *Alertas* → abrir la más grande → **Ver antes** | «En 2022 esto ya era una **poza minera**: el índice de verdor confundió el agua verde con vegetación. Para eso está la revisión humana.» | `11`–`12` |
| 10 | analista | Comentario → **Descartar** | «Descartada: el cliente nunca la verá. Queda en el historial con su motivo.» | `13-analista-descarta.jpg` |
| 11 | analista | En la siguiente: **Ver antes** / **Ver después** | «Aquí sí: bosque en 2022, arena minera en 2023.» | `14`–`15` |
| 12 | analista | Comentario → **Confirmar alerta** | «Confirmada: se avisa al concesionario en el sistema y por correo.» Mostrar el correo en la terminal. | `16-analista-confirma.jpg` |
| 13 | cliente | Recargar | Franja «Tiene 1 alerta nueva…», contador en *Avisos* y la alerta en el mapa. | `17-cliente-aviso.jpg` |
| 14 | cliente | *Avisos* → abrir la alerta | «Ubicación, área (9,3 ha), fechas y quién la validó.» | `18`–`19` |
| 15 | cliente | *Alertas* → **Exportar a Excel** | «Historial exportable como evidencia.» | `20-cliente-excel.jpg` |
| 16 | cliente | *Concesiones* → la concesión → **Descargar PDF** → *Resumen ejecutivo* | «Informe con la fuente y la resolución reales.» | `21-cliente-pdf.jpg` |
| 17 | (opcional) técnico | Subir el vuelo de 2024 y analizar 2023 → 2024 | «La minería siguió avanzando.» Si preguntan por qué la cobertura neta sube: «se revegetan pozas antiguas: la cobertura neta no es lo mismo que la pérdida». | — |

**Si algo falla en vivo:**
- **No sale el dibujo del polígono:** usa la herramienta **rectángulo**.
- **Algo no responde:** pasa al plan B (`cargar_demo --analizar`) o al video de respaldo.
- **Te equivocas de decisión:** el analista puede **corregir** con un motivo, y eso también queda en el historial.

**¿Por qué el administrador crea la concesión en el sistema y no en `/admin/`?** No hace falta `/admin/`: el administrador es superusuario y tiene la pantalla *Nueva concesión*, con el mapa y el dibujo del polígono. Es la misma pantalla que usa el analista. `/admin/` queda solo para tareas de mantenimiento.

## c) Mejoras desde el expediente, con cifras

El punto de partida es el código del expediente (commit `018a068`), auditado en `docs/AUDITORIA.md`. Todo cambio entró por un PR con la CI en verde: del #1 al #16.

| Aspecto | Expediente | Hoy | Evidencia |
|---|---|---|---|
| Pruebas automáticas | 22 | **131** | `python manage.py test` |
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
| Demo | Escena sintética | **Imágenes reales de Sentinel-2** (2022–2024) y 4 actores | `concesiones/demo_sentinel2/` |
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

**Pregunta extra (es muy probable): ¿por qué el detector marcó como pérdida una poza minera?**
Porque el índice de verdor (ExG) mide lo verde del color, y en 2022 el agua de esa poza era verde por las algas y los sedimentos. Para el índice, eso era «vegetación»; cuando la poza se rellenó con arena, apareció como «pérdida». Es una limitación conocida de trabajar solo con RGB. Así se maneja:
- **Hoy:** el analista la descarta con un motivo, y el cliente nunca la ve. Por eso ninguna alerta llega sin revisión humana.
- **Con NDVI** (infrarrojo cercano), el agua queda negativa y se distingue de la vegetación. Los drones RGB no lo tienen.
- **En la fase 2,** esos descartes son justamente los **negativos difíciles** con los que se entrena el modelo.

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
