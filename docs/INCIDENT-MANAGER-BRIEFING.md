# Incident Manager — Briefing

> **Feature branch:** `feature/incident-manager`
> **Base:** `main` (`bef567e`)
> **Empresa:** HealthCore — Red de Atención Ambulatoria
> **Equipo:** HealthCore Digital
> **CTO:** James Osei
> **Stakeholder principal:** Priya Nair (Head of Patient Experience)
> **Fecha del briefing:** Diciembre 2026

---

## 1. Contexto de Negocio

HealthCore opera 12 clínicas ambulatorias en EE. UU. (Texas, Florida, Georgia) y Reino Unido (Londres, Mánchester). Actualmente, los incidentes reportados por pacientes se recopilan en formatos diversos por clínica y se consolidan manualmente en una hoja de cálculo compartida.

El equipo de coordinación de pacientes, liderado por **Priya Nair**, registra incidentes de:

- Problemas de citas
- Disputas de facturación
- Preocupaciones sobre atención clínica
- Barreras de accesibilidad
- Asuntos administrativos

El objetivo es automatizar el análisis de estos reportes para obtener métricas confiables y precisas, para luego integrarlas en un dashboard de experiencia de pacientes.

---

## 2. Datos

### Archivo de entrada: `incidents-healthcore.csv`

| Campo                | Tipo    | Requerido | Formato                              |
| -------------------- | ------- | --------- | ------------------------------------ |
| `incident_id`        | string  | ✅        | `HC-XXXXXX`                          |
| `date`               | string  | ✅        | `YYYY-MM-DD`                         |
| `clinic_id`          | string  | ✅        | Código de clínica válido (12 sedes)  |
| `country`            | string  | ✅        | `US` o `UK`                          |
| `category`           | string  | ✅        | Una de 5 categorías (ver abajo)      |
| `description`        | string  | ✅        | Texto libre, mínimo 5 caracteres     |
| `status`             | string  | ✅        | `OPEN`, `CLOSED`, `DISCARDED`        |
| `patient_id`         | string  | ✅        | `PAT-XXXXXX` — **PHI (HIPAA/GDPR)**  |
| `satisfaction_score` | integer | ❌\*      | 1–5 (requerido si `status = CLOSED`) |

> ⚠️ **`patient_id` es información protegida (PHI).** El script **nunca** debe imprimir, registrar ni exportar valores de `patient_id`.

### Categorías válidas

| Código           | Descripción                                       |
| ---------------- | ------------------------------------------------- |
| `APPOINTMENT`    | Problema de agenda, espera excesiva, cancelación  |
| `BILLING`        | Disputa de facturación, seguros, cargo inesperado |
| `CLINICAL_CARE`  | Calidad asistencial, diagnóstico o tratamiento    |
| `ACCESSIBILITY`  | Barrera de idioma, acceso físico, comunicación    |
| `ADMINISTRATIVE` | Solicitud de historial, retraso, error documental |

### 12 clínicas (códigos)

| Código      | País | Sede                  |
| ----------- | ---- | --------------------- |
| `US-TX-01`  | US   | Austin — Main         |
| `US-TX-02`  | US   | Austin — North        |
| `US-TX-03`  | US   | Houston               |
| `US-FL-01`  | US   | Miami                 |
| `US-FL-02`  | US   | Orlando               |
| `US-FL-03`  | US   | Tampa                 |
| `US-GA-01`  | US   | Atlanta — Midtown     |
| `US-GA-02`  | US   | Atlanta — Buckhead    |
| `US-GA-03`  | US   | Savannah              |
| `UK-LON-01` | UK   | London — Canary Wharf |
| `UK-LON-02` | UK   | London — Kensington   |
| `UK-MAN-01` | UK   | Manchester            |

---

## 3. Reglas de Validación

Un registro es **inválido** si ocurre cualquiera de:

| Regla                                      | Descripción                      |
| ------------------------------------------ | -------------------------------- |
| `clinic_id` faltante o inválido            | Vacío o fuera de 12 códigos      |
| Incompatibilidad país/clínica              | `country` ≠ país del `clinic_id` |
| `category` faltante o inválida             | Vacía o fuera de 5 categorías    |
| `description` vacía                        | < 5 caracteres                   |
| Falta `patient_id`                         | No cumple `PAT-XXXXXX`           |
| `status = CLOSED` sin `satisfaction_score` | Cerrado sin puntaje              |
| `satisfaction_score` fuera de rango        | No está entre 1–5                |

---

## 4. Arquitectura Actual (ya implementada)

### CLI (`scripts/analyze.py`)

- Script Python que lee el CSV, llama al motor de análisis y muestra el reporte en consola.
- Ejecución: `python analyze.py <archivo.csv>`
- Pregunta si exportar resultados a CSV.

### API FastAPI (`services/api/src/api/incidents/`)

- **`analysis.py`** — Motor de análisis: validación de filas, cómputo de métricas, resultado estructurado (`AnalysisResult`).
- **`router.py`** — Endpoints REST:
  - `POST /api/incidents/analyze` — Subir CSV y obtener análisis (requiere JWT).
  - `GET /api/incidents/results/export` — Exportar resultados como CSV.
- **Seguridad:** JWT Bearer obligatorio; auditoría en `audit.log`; sin exposición de `patient_id`.

### Reporte de salida

```
============================================================
  HEALTHCORE — PATIENT INCIDENT REPORT ANALYSIS
  Source file: incidents-healthcore.csv
============================================================

TOTAL RECORDS IN FILE .......... 100
  ├─ Valid records ................ 94
  └─ Invalid / incomplete .......... 6

INVALID RECORDS BREAKDOWN
  ├─ Invalid or missing clinic_id .. 1
  ├─ Country/clinic mismatch ....... 1
  ├─ Invalid or missing category ... 1
  ├─ Empty description ............. 1
  ├─ Missing patient_id ............ 1
  └─ Closed case, no score ......... 1

BREAKDOWN BY CATEGORY (valid records)
  ├─ APPOINTMENT .................. 30  (31.9%)
  ├─ BILLING ...................... 20  (21.3%)
  ├─ CLINICAL_CARE ................ 14  (14.9%)
  ├─ ACCESSIBILITY ................ 17  (18.1%)
  └─ ADMINISTRATIVE ............... 13  (13.8%)

BREAKDOWN BY STATUS (valid records)
  ├─ OPEN ......................... 28  (29.8%)
  ├─ CLOSED ....................... 52  (55.3%)
  └─ DISCARDED .................... 14  (14.9%)

BREAKDOWN BY COUNTRY (valid records)
  ├─ US ........................... 61  (64.9%)
  └─ UK ........................... 33  (35.1%)

SATISFACTION INDEX (closed cases)
  Scored cases: 52 of 52
  Average score: 3.58 / 5.00
  ├─ Score 1 (Very dissatisfied) ... 3
  ├─ Score 2 (Dissatisfied) ........ 5
  ├─ Score 3 (Neutral) ............ 12
  ├─ Score 4 (Satisfied) .......... 23
  └─ Score 5 (Very satisfied) ...... 9
```

---

## 5. Regulación y Compliance

- **HIPAA** (EE. UU.): `patient_id` es PHI — prohibido su exposición en logs, salidas o exportaciones.
- **UK GDPR** (Reino Unido): mismos requisitos de protección de datos personales.
- **Auditoría:** Cada operación de análisis y exportación se registra en `audit.log` (quién, qué, cuándo — sin datos de pacientes).

---

## 6. Estado Actual del Proyecto

### ✅ Implementado

- CLI de análisis (`scripts/analyze.py`)
- API REST con 2 endpoints (`/analyze`, `/results/export`)
- Motor de análisis con 7 reglas de validación
- Seguridad JWT + auditoría
- README documentado
- Datos de prueba (100 registros, 94 válidos + 6 inválidos)

### 🔮 Próximos pasos potenciales (por definir)

- Integración con dashboard de experiencia de pacientes (backoffice Next.js)
- Catálogo oficial de categorías (actual: decisión de mantener las 5 actuales)
- HTTPS/TLS en producción
- Ampliación a histórico completo (actualmente 100 registros de prueba)
- Tests automatizados

---

> Documentación generada a partir de `scripts/incidents-BRIEFING.es.md`, `memory-bank/`, y el código fuente existente.
