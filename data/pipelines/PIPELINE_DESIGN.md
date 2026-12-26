# Pipeline de Desempeño de Negocio — HealthCore

## Diseño Técnico (Parte 1 de 3)

> **Documento:** `data/pipelines/PIPELINE_DESIGN.md`  
> **Rama:** `docs/plan-pipeline`  
> **Audiencia:** Dra. Okonkwo (CEO), Claire (CCO), James Osei (CTO)  
> **Frecuencia de entrega:** Mensual, primer día hábil del mes  
> **Idempotencia:** Upsert por `UNIQUE (clinic_id, month_start)`

---

## Fase 1 — Estado Actual y Brecha

### Estado actual verificado en el repositorio

Tras explorar el monorepo (servicios, datos, documentación) en la rama `docs/plan-pipeline`, se verificó lo siguiente:

| Componente                                          | Estado                                                  | Archivo/Ubicación                    |
| --------------------------------------------------- | ------------------------------------------------------- | ------------------------------------ |
| API existente                                       | ✅ Funcionando                                          | `services/api/app/main.py`           |
| Módulo proveedores                                  | ✅ CRUD completo                                        | `services/api/app/suppliers/`        |
| Módulo incidentes                                   | ✅ Análisis CSV, endpoint `POST /api/incidents/analyze` | `services/api/app/incidents/`        |
| Auditoría                                           | ✅ Log JSON por línea                                   | `services/api/app/core/audit.py`     |
| Base de datos                                       | ✅ TinyDB (`db.json`)                                   | `services/api/app/core/database.py`  |
| Módulo `services/telemetry/`                        | ❌ **No existe**                                        | No hay carpetas ni archivos          |
| Módulo `services/reporting/`                        | ❌ **No existe**                                        | Se creará en esta iniciativa         |
| `docs/telemetry/event-schemas.json`                 | ❌ **No existe**                                        | Pendiente de PR de telemetría        |
| Tabla `telemetry_events`                            | ❌ **No existe**                                        | Se creará vía proyecto de telemetría |
| Tabla `reporting.monthly_clinic_supply_performance` | ❌ **No existe**                                        | Se creará en este pipeline           |
| Endpoints de reportes mensuales                     | ❌ **No existen**                                       | Se crearán en `services/reporting/`  |
| Orquestación Prefect                                | ❌ **No existe**                                        | `data/pipelines/` está vacío         |

### Brecha de negocio

**Pregunta sin responder:** La Dra. Okonkwo (CEO) y Claire (CCO) no tienen visibilidad consolidada del desempeño de insumos clínicos por clínica y país. Actualmente no existe un reporte mensual que responda:

- ¿Cuánto gastamos en insumos por clínica cada mes?
- ¿Qué clínicas están teniendo quiebres de stock críticos?
- ¿Qué insumos están próximos a vencer y representan riesgo financiero?
- ¿Cómo se compara el consumo entre clínicas de US y UK?

No hay integración entre los sistemas de inventario de las 12 clínicas (US-TX-01…UK-MAN-01). Los datos de telemetría de insumos se capturarían de forma independiente por clínica y deben consolidarse en un pipeline único.

---

## Fase 2 — Diseño del Pipeline

### Propósito (una frase)

**"Reporte Mensual de Desempeño de Insumos por Clínica":** pipeline mensual que extrae los 4 eventos de telemetría de insumos clínicos (`inbound_order_created`, `outbound_order_created`, `stock_threshold_triggered`, `supply_expiry_flagged`) desde `telemetry_events` (solo lectura), los transforma en los 4 KPIs del negocio (`total_supply_cost`, `supply_consumption_count`, `critical_stockout_count`, `expiry_risk_count`) agregados por clínica y mes calendario, y los carga en `reporting.monthly_clinic_supply_performance` para consumo de la junta directiva (Dra. Okonkwo y Claire) mediante endpoints REST en `services/reporting/`.

### Extracción (origen)

| Propiedad                | Valor                                                                                                                                                                                         |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Tabla origen**         | `telemetry_events` (base de datos compartida, servicio de telemetría externo)                                                                                                                 |
| **Modo de acceso**       | Solo lectura — el pipeline **nunca** escribe en `telemetry_events`                                                                                                                            |
| **Cadencia**             | Ejecución mensual el primer día hábil del mes (ventana: mes calendario anterior completo)                                                                                                     |
| **Payload de eventos**   | Cada fila contiene al menos: `event_id`, `event_type`, `clinic_id`, `timestamp`, `properties` (JSON)                                                                                          |
| **Filtro de extracción** | `WHERE event_type IN ('inbound_order_created', 'outbound_order_created', 'stock_threshold_triggered', 'supply_expiry_flagged') AND timestamp >= month_start AND timestamp < next_month_start` |

#### Eventos de origen (diccionario)

| Evento                      | Propósito                                  | Campos clave en `properties`                                               |
| --------------------------- | ------------------------------------------ | -------------------------------------------------------------------------- |
| `inbound_order_created`     | Llegada de insumos a la clínica            | `supply_id`, `quantity`, `unit_cost` (o `total_cost`) — **ver nota abajo** |
| `outbound_order_created`    | Consumo/salida de insumos de la clínica    | `supply_id`, `quantity`                                                    |
| `stock_threshold_triggered` | Alerta de quiebre de stock (nivel crítico) | `supply_id`, `current_level`, `threshold`, `supply_name`                   |
| `supply_expiry_flagged`     | Alerta de vencimiento próximo              | `supply_id`, `expiry_date`, `days_until_expiry`, `supply_name`             |

> **⚠️ Nota — Cambio aditivo pendiente en `inbound_order_created`:**  
> El evento `inbound_order_created` necesita un campo de costo para calcular `total_supply_cost`. El archivo `docs/telemetry/event-schemas.json` **no existe en esta rama** (el PR de telemetría aún no está mergeado).  
> **Extensión propuesta:** Agregar ADITIVAMENTE al esquema de `inbound_order_created` el campo `total_cost` (`number`, obligatorio) en `properties`. No se elimina ningún campo existente.  
> **Acción:** Una vez que `docs/telemetry/event-schemas.json` esté disponible, modificar ese archivo para incluir `total_cost`. Hasta entonces, este pipeline asume que el campo estará presente y validará su existencia en la extracción.

### Diagrama de flujo (Mermaid)

```mermaid
flowchart LR
    subgraph Extracción
        A1[telemetry_events<br/>Solo lectura] --> A2[Filtrar por<br/>4 event_types]
        A2 --> A3[Ventana mensual<br/>UTC]
    end

    subgraph Transformación
        A3 --> B1[Agrupar por<br/>clinic_id + mes]
        B1 --> B2[Calcular KPIs:<br/>• total_supply_cost<br/>• supply_consumption_count<br/>• critical_stockout_count<br/>• expiry_risk_count]
        B2 --> B3[Asignar country y currency<br/>según clinic_id]
    end

    subgraph Carga
        B3 --> C1[Upsert en<br/>reporting.monthly_clinic_supply_performance]
        C1 --> C2[Registrar ejecución<br/>en pipeline_runs]
    end
```

**Etapa 1 — Extracción:** Consulta `telemetry_events` con filtro de tipo de evento y ventana de tiempo. Cada fila se valida: si un `event_id` ya fue procesado en una corrida anterior, se omite (dedup por `event_id` a nivel de ingesta).

**Etapa 2 — Transformación:** Los eventos se agrupan por `clinic_id` y mes calendario (truncando `timestamp` a `month_start`). Para cada grupo:

- `total_supply_cost` = SUM(`properties.total_cost`) de eventos `inbound_order_created`
- `supply_consumption_count` = COUNT(\*) de eventos `outbound_order_created`
- `critical_stockout_count` = COUNT(\*) de eventos `stock_threshold_triggered`
- `expiry_risk_count` = COUNT(\*) de eventos `supply_expiry_flagged`
- `country` y `currency` se derivan del mapping de clínicas

**Etapa 3 — Carga:** Upsert en la tabla destino usando `ON CONFLICT (clinic_id, month_start) DO UPDATE`.

### Estrategia contra duplicados

| Nivel                | Estrategia           | Detalle                                                                                                                                                       |
| -------------------- | -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Ingesta**          | Dedup por `event_id` | Se mantiene un conjunto de `event_id` ya procesados por corrida. Si el mismo evento aparece en múltiples extracciones (ej. replay), se ignora.                |
| **Carga**            | Upsert               | La tabla destino tiene `UNIQUE (clinic_id, month_start)`. El pipeline ejecuta `INSERT … ON CONFLICT DO UPDATE` reemplazando los valores de KPIs.              |
| **Corrida completa** | `pipeline_runs`      | Cada ejecución genera un `run_id`. Si una corrida falla a medio camino, la siguiente puede sobreescribir los datos parciales porque el upsert es idempotente. |

### Tabla destino

**Nombre exacto:** `reporting.monthly_clinic_supply_performance`

```sql
CREATE TABLE reporting.monthly_clinic_supply_performance (
    id              BIGSERIAL PRIMARY KEY,
    clinic_id       TEXT        NOT NULL,
    country         TEXT        NOT NULL,   -- 'US' o 'UK'
    month_start     DATE        NOT NULL,   -- Primer día del mes, UTC
    total_supply_cost NUMERIC   NOT NULL DEFAULT 0,
    supply_consumption_count INTEGER NOT NULL DEFAULT 0,
    critical_stockout_count  INTEGER NOT NULL DEFAULT 0,
    expiry_risk_count       INTEGER NOT NULL DEFAULT 0,
    currency        TEXT        NOT NULL,   -- 'USD' o 'GBP'
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_clinic_month UNIQUE (clinic_id, month_start)
);
```

**Grano:** Una fila por `(clinic_id, month_start)`.  
**Dimensiones:** `clinic_id`, `country`, `month_start`.  
**Moneda:** `USD` para clínicas US, `GBP` para clínicas UK — sin conversión (v2).  
**Currency mapping:** según el mapa de clínicas de HealthCore (12 clínicas: 9 US, 3 UK).

### Endpoints de `services/reporting/`

| Endpoint                                           | Método | Propósito                                                                       |
| -------------------------------------------------- | ------ | ------------------------------------------------------------------------------- |
| `GET /reporting/pipeline-runs/latest`              | GET    | Estado y metadatos de la última ejecución del pipeline                          |
| `POST /reporting/pipeline-runs`                    | POST   | Disparo manual del pipeline (ejecuta `run_pipeline` en `data/pipelines/`)       |
| `GET /reporting/monthly-clinic-supply-performance` | GET    | KPIs calculados, con filtros opcionales (`clinic_id`, `month_start`, `country`) |

---

## Fase 3 — Resiliencia

### Idempotencia explícita

**Escenario: Fallo en carga con datos parciales**

1. **Primera corrida:** El pipeline extrae datos de enero y transforma correctamente. Durante la carga, logra insertar 5 de 12 clínicas, luego falla (caída de red, timeout de BD).
2. **Estado después del fallo:** La tabla tiene 5 filas para enero, incompleta. No hay forma de saber cuántas filas debería haber solo mirando los datos.
3. **Segunda corrida (reintento):**
   - El pipeline detecta que ya existe una entrada para `(clinic_id, month_start)` en esas 5 clínicas.
   - Como usa **upsert** (`INSERT … ON CONFLICT DO UPDATE`), las 5 filas existentes se actualizan con los valores correctos.
   - Las 7 clínicas faltantes se insertan.
   - **Resultado:** Las 12 filas quedan correctas. No hay duplicados ni datos parciales.

### Eventos tardíos (late-arriving events)

**Escenario:** Un evento de marzo llega al sistema el 5 de abril (después de que el pipeline de marzo ya se ejecutó).

**Estrategia:**

1. El pipeline, al detectar un evento con `timestamp` dentro de una ventana ya procesada, recalcula el mes completo para esa clínica.
2. Vuelve a ejecutar la agregación completa de ese mes y clínica, y hace upsert del resultado.
3. Se registra en la tabla `pipeline_runs` una entrada con `invalidation_run_id` que indica qué corrida está siendo recalculada y por qué.
4. **Consideración:** Solo se recalcula la clínica afectada, no todo el mes — granularidad clínica para minimizar computación.

### Log de ejecución (`pipeline_runs`)

Cada ejecución del pipeline registra una fila en la tabla de control `pipeline_runs` con los siguientes campos:

| #   | Campo                 | Tipo        | Justificación de auditoría                                                                 |
| --- | --------------------- | ----------- | ------------------------------------------------------------------------------------------ |
| 1   | `run_id`              | UUID (PK)   | Identificador único de la ejecución; trazabilidad extrema                                  |
| 2   | `status`              | TEXT        | Estado (`running`, `completed`, `failed`, `invalidated`) — saber si la corrida fue exitosa |
| 3   | `window_start`        | TIMESTAMPTZ | Inicio de la ventana de datos procesados — qué mes se procesó                              |
| 4   | `window_end`          | TIMESTAMPTZ | Fin de la ventana — límite superior del periodo                                            |
| 5   | `started_at`          | TIMESTAMPTZ | Cuándo comenzó la ejecución — SLA temporal                                                 |
| 6   | `completed_at`        | TIMESTAMPTZ | Cuándo terminó — duración de la corrida                                                    |
| 7   | `rows_processed`      | INTEGER     | Cantidad de eventos leídos — volumen de datos                                              |
| 8   | `rows_upserted`       | INTEGER     | Filas insertadas/actualizadas en destino — integridad de carga                             |
| 9   | `error_message`       | TEXT        | Mensaje de error si falló — diagnóstico de fallos                                          |
| 10  | `invalidation_run_id` | UUID        | Si esta corrida invalida/recalcula una anterior — trazabilidad de correcciones             |
| 11  | `triggered_by`        | TEXT        | `scheduled` o `manual` — origen de la ejecución                                            |

### Heartbeat / Alerta de silencio

- Si el pipeline no se ejecuta después de **35 días** desde la última corrida exitosa (es decir, 5 días después del vencimiento del ciclo mensual), un monitor externo (cron/GitHub Actions heartbeat) dispara una alerta al equipo de HealthCore Digital.
- La alerta se envía a un canal de Slack/Teams y por email a James Osei (CTO).
- El heartbeat se implementa como un endpoint simple `GET /reporting/pipeline-runs/health` que devuelve `{"last_successful_run": "...", "status": "ok" | "overdue"}`.
- **Silencio vs. ausencia:** Si una clínica reporta 0 eventos en un mes, se inserta una fila con todos los KPIs en 0. Esto distingue "no hay datos" (fila con ceros) de "el pipeline no se ejecutó" (sin fila en `pipeline_runs`).

---

## Fase 4 — Mapeo a Prefect

### Flow principal

```python
from prefect import flow
from data.pipelines.extract import extract_telemetry_events
from data.pipelines.transform import transform_to_kpis
from data.pipelines.load import upsert_monthly_performance

@flow(name="monthly-clinic-supply-performance")
def monthly_supply_performance_flow(window_start: str, window_end: str, run_id: str = None):
    """Flow principal: extrae, transforma y carga KPIs mensuales de insumos."""
    events = extract_telemetry_events(window_start, window_end)
    kpis = transform_to_kpis(events)
    upsert_monthly_performance(kpis, run_id)
```

### Tasks (≥3)

```python
from prefect import task

@task(name="extract-telemetry-events")
def extract_telemetry_events(window_start: str, window_end: str) -> list[dict]:
    """Extrae eventos de telemetría filtrados por tipo y ventana de tiempo.

    Estados: Running → extracción en curso
             Completed → datos extraídos correctamente
             Failed → error de conexión/query
    """
    ...

@task(name="transform-to-clinic-kpis")
def transform_to_kpis(events: list[dict]) -> list[dict]:
    """Agrupa eventos por clinic_id y mes, calcula los 4 KPIs por grupo.

    Estados: Running → transformación en curso
             Completed → KPIs calculados
             Failed → error de transformación
    """
    ...

@task(name="upsert-performance-data")
def upsert_monthly_performance(kpis: list[dict], run_id: str) -> int:
    """Upsert de KPIs en reporting.monthly_clinic_supply_performance.

    Estados: Running → cargando datos
             Completed → N filas upsertedas
             Failed → error de base de datos
    """
    ...

@task(name="log-pipeline-run")
def log_pipeline_run(run_id: str, status: str, ...):
    """Registra la ejecución del pipeline en la tabla pipeline_runs."""
    ...
```

### States

- **Running**: La ejecución está en progreso
- **Completed**: El pipeline terminó exitosamente (todas las tareas OK)
- **Failed**: El pipeline falló en alguna etapa; se registra `error_message`

### Prefect Blocks

| Block                 | Propósito                                                              |
| --------------------- | ---------------------------------------------------------------------- |
| **Supabase Database** | Conexión a la base de datos PostgreSQL de HealthCore                   |
| **Slack Webhook**     | Notificación de fallos/heartbeat                                       |
| **JSON Variable**     | Configuración del pipeline (IDs de clínicas, mapping country/currency) |

---

## Fase 5 — Integración con `services/reporting/`

### Endpoints

#### 1. `GET /reporting/pipeline-runs/latest`

- **Propósito:** Consultar el estado de la última ejecución del pipeline
- **Función que importa:** `data.pipelines.metadata.get_latest_run()`
- **Respuesta:**
  ```json
  {
    "run_id": "uuid",
    "status": "completed",
    "window_start": "2026-01-01T00:00:00Z",
    "window_end": "2026-01-31T23:59:59Z",
    "started_at": "2026-02-01T08:00:00Z",
    "completed_at": "2026-02-01T08:05:30Z",
    "rows_processed": 12450,
    "rows_upserted": 12
  }
  ```

#### 2. `POST /reporting/pipeline-runs`

- **Propósito:** Disparar manualmente el pipeline (útil para recálculos o eventos tardíos)
- **Función que importa:** `data.pipelines.orchestrator.run_manual_pipeline()`
- **Body:**
  ```json
  {
    "window_start": "2026-01-01",
    "window_end": "2026-01-31",
    "reason": "late_arriving_events"
  }
  ```
- **Respuesta:**
  ```json
  {
    "run_id": "uuid",
    "status": "running",
    "message": "Pipeline triggered. Check GET /reporting/pipeline-runs/latest for completion."
  }
  ```

#### 3. `GET /reporting/monthly-clinic-supply-performance`

- **Propósito:** Obtener los KPIs calculados con filtros
- **Función que importa:** `data.pipelines.queries.get_monthly_performance(clinic_id, month_start, country)`
- **Parámetros de consulta:** `clinic_id` (opcional), `month_start` (opcional YYYY-MM-DD), `country` (opcional `US`/`UK`)
- **Respuesta:**
  ```json
  {
    "data": [
      {
        "clinic_id": "US-TX-01",
        "country": "US",
        "month_start": "2026-01-01",
        "total_supply_cost": 45200.5,
        "supply_consumption_count": 340,
        "critical_stockout_count": 2,
        "expiry_risk_count": 5,
        "currency": "USD"
      }
    ],
    "total": 12,
    "window": "2026-01"
  }
  ```

> **Principio:** Ninguno de estos endpoints contiene lógica ETL. Solo consultan resultados ya calculados o disparan el pipeline. La orquestación vive en `data/pipelines/`, las consultas en `data/pipelines/queries.py`, el modelo en la BD.

---

## Preguntas de Diseño (Q&A)

### 1. Duplicados por `event_id`

Cada evento en `telemetry_events` tiene un `event_id` único. Durante la extracción, el pipeline mantiene una caché en memoria (o tabla temporal) de `event_id` ya procesados. Si el mismo `event_id` aparece en dos extracciones, se descarta la segunda ocurrencia. Esto protege contra replays accidentales del servicio de telemetría.

### 2. Reintento tras fallo

Si el pipeline falla en la etapa de carga después de haber insertado datos parciales, la siguiente ejecución: (a) detecta datos existentes por `(clinic_id, month_start)`, (b) hace upsert en lugar de insert, (c) completa las filas faltantes. El resultado es idempotente. Se recomienda un máximo de 3 reintentos con backoff exponencial (5s, 25s, 125s).

### 3. Eventos tardíos

Si un evento con `timestamp` de marzo llega en abril:

- El pipeline de abril detecta eventos cuya ventana original ya fue procesada.
- Recalcula **solo** la clínica afectada para el mes correspondiente.
- Upsert del nuevo KPI.
- Registra en `pipeline_runs` con `invalidation_run_id` apuntando a la corrida original.
- Opcionalmente, notifica a Claire (CCO) que un reporte fue actualizado retroactivamente.

### 4. Silencio vs. ausencia (heartbeat)

- **Silencio:** El pipeline no se ejecuta cuando debería → alerta de heartbeat.
- **Ausencia:** Una clínica no genera eventos en todo un mes → el pipeline inserta una fila con KPIs en 0 para esa clínica.
- **Diferencia:** La tabla destino siempre tiene 12 filas por mes (una por clínica). Si faltan filas, es un bug.
- El monitor `GET /reporting/pipeline-runs/health` verifica que `last_successful_run` esté dentro de los últimos 35 días.

### 5. Trazabilidad (`request_id` / `run_id`)

Cada ejecución del pipeline recibe un `run_id` (UUID v4) generado al inicio. Ese `run_id` se propaga:

- En cada fila de log del pipeline
- En cada fila upsertada en la tabla destino (como metadato externo en `pipeline_runs`)
- En la respuesta de los endpoints de reporting
- En los mensajes de error/notificación

Esto permite rastrear un dato en la tabla destino hasta la ejecución que lo produjo.

### 6. Crecimiento vs. pérdida de datos

- `telemetry_events` retiene eventos históricos por política de retención (mínimo 24 meses según HIPAA/GDPR).
- `reporting.monthly_clinic_supply_performance` es una tabla agregada (12 filas/mes), no crece linealmente con los eventos.
- `pipeline_runs` crece a 1 fila/ejecución (~12 filas/año si solo mensual, más si hay recálculos).
- **Riesgo de pérdida:** Si la tabla agregada se pierde, se puede regenerar completamente desde `telemetry_events` (reprocesamiento total), porque la tabla origen es append-only.

### 7. Checkpoint de fase en `pipeline_runs`

Cada etapa del pipeline registra su progreso:

- `extract_started`, `extract_completed`
- `transform_started`, `transform_completed`
- `load_started`, `load_completed`

Estos checkpoints permiten saber exactamente dónde falló una ejecución. El reintento puede reanudar desde el último checkpoint completado.

### 8. Buffer offline del cliente + Dedup en servidor

Si una clínica pierde conectividad y acumula eventos localmente, al reconectarse envía un batch. El servidor de telemetría debe:

- Aceptar el batch completo.
- Usar `event_id` para deduplicar: eventos ya recibidos previamente se ignoran.
- Este mecanismo es transparente para el pipeline — la tabla `telemetry_events` ya tiene los eventos deduplicados cuando el pipeline los lee.

### 9. `Idempotency-Key` en `POST /telemetry`

El endpoint de ingesta de telemetría (en el servicio de telemetría, no en este pipeline) debe soportar una cabecera `Idempotency-Key` en las peticiones POST. Si el cliente retransmite la misma petición (misma clave), el servidor no crea eventos duplicados. Esto es especialmente importante para el buffer offline del cliente.

### 10. Corridas concurrentes (lock por ventana + `run_id` único)

El pipeline **no** debe ejecutarse concurrentemente para la misma ventana de tiempo. Estrategia:

- **Lock por ventana:** Al iniciar, el pipeline verifica si existe una ejecución `running` para la misma `(window_start, window_end)` en `pipeline_runs`. Si existe, aborta o espera.
- **run_id único:** Cada ejecución genera su propio `run_id`. Si una segunda ejecución forzada ocurre, se le asigna un `run_id` diferente y se registra como `failed` la primera.
- **Alternativa:** Usar el mecanismo de `concurrency` de Prefect para limitar a 1 ejecución concurrente del flow.

---

## Apéndice — Cambio aditivo pendiente

### Esquema propuesto para `docs/telemetry/event-schemas.json`

Este archivo debe crearse como parte del PR de telemetría. Una vez disponible, agregar en la sección de `inbound_order_created`:

```json
{
  "event_type": "inbound_order_created",
  "description": "Llegada de insumos a la clínica",
  "properties": {
    "...existing fields...": "...",
    "total_cost": {
      "type": "number",
      "required": true,
      "description": "Costo total de la orden de entrada en la moneda local de la clínica (USD o GBP)"
    }
  }
}
```

> **Estado actual:** El archivo `docs/telemetry/event-schemas.json` no existe en la rama `docs/plan-pipeline`. No se ha creado ni modificado ningún archivo en `docs/telemetry/`. El cambio queda documentado aquí para su inclusión cuando el PR de telemetría esté mergeado.
