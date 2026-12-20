# Base de datos

PostgreSQL, 9 tablas propias: 7 del dominio, más el historial de revisiones y los intentos de acceso. Django crea además sus tablas internas: sesiones, permisos y migraciones.

```mermaid
erDiagram
    CONCESIONARIA ||--o{ USUARIO : "tiene (rol concesionario)"
    CONCESIONARIA ||--o{ CONCESION : "es titular de"
    CONCESION ||--o{ VUELO : "se monitorea con"
    USUARIO ||--o{ VUELO : "opera"
    VUELO ||--o{ IMAGEN : "produce"
    CONCESION ||--o{ ANALISIS : "se analiza en"
    IMAGEN ||--o{ ANALISIS : "antes / después"
    USUARIO ||--o{ ANALISIS : "ejecuta"
    ANALISIS ||--o{ ALERTA : "genera"
    CONCESION ||--o{ ALERTA : "recibe"
    USUARIO ||--o{ ALERTA : "revisa"
    ALERTA ||--o{ REVISION_ALERTA : "historial"
    USUARIO ||--o{ REVISION_ALERTA : "decide"

    USUARIO {
        bigint id PK
        varchar username UK
        varchar rol "tecnico | analista | concesionario"
        bigint concesionaria_id FK "solo concesionario"
        varchar telefono
    }
    CONCESIONARIA {
        bigint id PK
        varchar razon_social
        varchar ruc UK "11 dígitos"
        varchar plan "basico | pro | enterprise"
        boolean activa
    }
    CONCESION {
        bigint id PK
        bigint concesionaria_id FK
        varchar nombre
        varchar codigo_contrato UK
        varchar tipo "ecoturismo | conservacion | maderable"
        jsonb limite "polígono [[lon,lat],...]"
        numeric area_ha "calculada"
    }
    VUELO {
        bigint id PK
        bigint concesion_id FK
        bigint operador_id FK
        date fecha_vuelo
        varchar dron
        int altitud_m
    }
    IMAGEN {
        bigint id PK
        bigint vuelo_id FK
        varchar archivo
        varchar fuente "dron | satelite"
        float norte
        float sur
        float este
        float oeste
        int ancho_px
        int alto_px
    }
    ANALISIS {
        bigint id PK
        bigint concesion_id FK
        bigint imagen_antes_id FK
        bigint imagen_despues_id FK
        bigint ejecutado_por_id FK
        varchar estado "completado | error"
        float cobertura_antes_pct
        float cobertura_despues_pct
        float area_perdida_m2
        varchar imagen_resultado
    }
    ALERTA {
        bigint id PK
        bigint analisis_id FK
        bigint concesion_id FK
        float latitud
        float longitud
        jsonb poligono
        float area_m2
        varchar tipo_cambio "claro | trocha | perdida"
        varchar gravedad "baja | media | alta"
        boolean dentro_concesion
        varchar estado "pendiente | confirmada | descartada"
        bigint revisado_por_id FK
        timestamp fecha_revision
    }
    REVISION_ALERTA {
        bigint id PK
        bigint alerta_id FK
        varchar estado_anterior
        varchar estado_nuevo
        bigint revisado_por_id FK
        text comentario
        timestamp fecha
    }
    INTENTO_ACCESO {
        bigint id PK
        varchar usuario "normalizado; se borra a los 30 días"
        inet ip
        boolean exito
        timestamp creado
    }
```

## Decisiones de diseño

- **Estado en la alerta e historial aparte.** La alerta guarda su estado actual: pendiente, confirmada o descartada, con quién la revisó y cuándo. Cada decisión, y cada corrección con su motivo obligatorio, queda además en `revision_alerta`, que no se edita. Así una corrección no borra la decisión anterior (M4 en la auditoría). La revisión bloquea la fila (`select_for_update`) para que dos analistas no decidan a la vez.
- **Intentos de acceso.** `intento_acceso` existe para el límite de intentos de inicio de sesión. Guarda el usuario normalizado y la IP, que son datos personales; por eso se borra a los 30 días.
- **Geometría en JSON, no en PostGIS.** Ver el [ADR 0003](adr/0003-geometria-en-json-sin-postgis.md).
- **Integridad.** Casi todas las relaciones usan `PROTECT`: no se puede borrar una concesión con vuelos, ni una imagen usada en un análisis. Así se conserva la trazabilidad de la evidencia (RNF-003).
- **Aislamiento por cliente.** El usuario con rol concesionario está ligado a su `concesionaria`, y todas las consultas filtran por ella (`cuentas/permisos.py`).
- **`alerta.concesion_id` está duplicado a propósito** (también se puede llegar a él por `analisis`) para filtrar el historial y el mapa rápido.
