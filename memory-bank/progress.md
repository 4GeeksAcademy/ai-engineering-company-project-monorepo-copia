# Progress Log

## Fecha: 27 de Noviembre, 2026

### Completado

- Limpieza de archivos indebidos en el monorepo (commit `076f1c2` y siguientes):
  - Removidos del tracking 12 archivos generados: `services/api/__pycache__/*.pyc` (6) y `services/api/healthcore_suppliers_api.egg-info/*` (6). Siguen en disco, fuera de Git.
  - `.gitignore` raíz reescrito completo: `node_modules/`, `__pycache__/`, `*.pyc`, `.venv/`, `*.egg-info/`, `.next/`, `build/`, `dist/`, `.env`, logs, `.DS_Store`. Se eliminaron líneas duplicadas y un carácter corrupto ("anǭlisis").
  - `services/api/.gitignore` limpiado (`__pycache__/` duplicado) y con `*.egg-info/`.
  - `services/api/db.json` fuera del tracking (`git rm --cached`): es regenerable con `uv run seed` y ya estaba en su `.gitignore`; la decisión constaba en este archivo pero se perdió al mergear. El archivo local se conserva.
  - `uis/backoffice/.gitignore`: añadido `!.env.example` para que la plantilla de ejemplo no quede atrapada por `.env*`.
- Verificado en GitHub: el árbol de `main` no contiene `node_modules`, `__pycache__`, `egg-info`, `.pyc` ni `.venv` (árbol completo, no truncado).
- Decisión: **no reescribir historial** para purgar los ~598 blobs de `node_modules` heredados del upstream. Repo de 15 MiB (límite GitHub 1 GB); el `--force push` rompería clones, Codespaces y ramas abiertas. Reevaluar si el repo supera ~500 MB.

### Pendiente

- Validar y confirmar los commits con el desarrollador (hecho: aprobación "sí" del desarrollador para db.json + .env.example).

## Fecha: 18 de Noviembre, 2026

### Completado

- Análisis de incidencias compartido en `services/api/src/api/incidents/analysis.py`, usado por la CLI `scripts/analyze.py` y por la API FastAPI.
- Rutas FastAPI `POST /api/incidents/analyze` y `GET /api/incidents/results/export`; exportan solo métricas agregadas.
- Retirados `services/api/app.py` (Flask) y `uis/backoffice/app.py` (Streamlit); nuevo frontend Next.js en `uis/backoffice`.
- Middleware CORS restaurado en `services/api/src/api/main.py` solo para `http://localhost:3000`.
- `scripts/incidents-HEALTHCORE.csv` ahora contiene los 100 registros de prueba; `scripts/incidents-HEALTHCORE-datos-prueba.csv` es una copia y `scripts/analizar-datos-prueba.sh` lo ejecuta.
- README de la API actualizado con alcance, datos de prueba y exportación.

### Pendiente

- Confirmar catálogo de categorías y valores de referencia del briefing.
- Validar y confirmar el commit con el desarrollador.

## Fecha: 17 de Noviembre, 2026

### ✅ Completado en esta sesión

- ✓ Configuración de memoria del agente (memory-bank/) — 3 archivos documentados
  - `projectbrief.md` — Descripción de HealthCore y su contexto de negocio
  - `techContext.md` — Stack tecnológico y estructura del monorepo
  - `progress.md` — Registro de progreso (actualizado con fecha real)

- ✓ Definición de AGENTS.md — Flujo obligatorio de 4 pasos antes de commit
  - Paso 1: Revisar errores de sintaxis
  - Paso 2: Actualizar memory-bank/progress.md
  - Paso 3: Pedir confirmación del desarrollador
  - Paso 4: Hacer commit con mensaje claro

- ✓ Creación de carpeta `.agents/rules/` con 2 reglas documentadas
  - `compliance-and-data-access.md` — Regla HIPAA/GDPR (siempre activa)
  - `folder-structure.md` — Regla de ubicación de código (siempre activa)

- ✓ Creación de skill: `validate-precommit.md`
  - Skill para validar sintaxis, secrets, carpetas y documentación antes de commit
  - Incluye fases de validación, criterios de aceptación y pseudocódigo
  - Integrada con el flujo de AGENTS.md

### 📋 Estado de Requisitos

- [x] memory-bank/ con 3 archivos (projectbrief, techContext, progress)
- [x] AGENTS.md con 4 pasos de commit documentados
- [x] .agents/rules/ con al menos 2 reglas + alcance de aplicación
- [x] Skill implementada con objetivo, inputs y criterios verificables
- [x] Claridad sobre /uis/website, /uis/backoffice y /services
- [x] Sin carpetas de app paralelas creadas

### 🎯 Próximos Pasos

- Crear PR hacia main desde feature/agent-memory-bank
- Incluir enlace a AGENTS.md en descripción de PR
- Completar review y merge a main
- Comenzar con desarrollo de features específicas de HealthCore

## Fecha: 18 de Noviembre, 2026 (rama feature/agent-memory-bank-v2)

### Completado

- Controles de seguridad aprobados por el desarrollador, implementados en `services/api`:
  - `/api/incidents/analyze` y `/api/incidents/results/export` exigen token JWT Bearer (401 sin token).
  - Módulo `core/audit.py`: escribe `audit.log` (JSON por línea) con login, análisis y exportación; sin contraseñas, tokens ni contenido de CSV.
  - Login registra éxito y fallo (sin email intentado).
  - `audit.log` añadido a `.gitignore`; README actualizado con token y auditoría.
- Verificación HTTP en copia temporal: 401 sin token, 200 con token, 404 export sin análisis, `/records` protegido, auditoría correcta, sin trazas en servidor.
- Rama nueva `feature/agent-memory-bank-v2` desde `main`; la rama antigua `feature/agent-memory-bank` no se modificó.

- Los 401 de rutas protegidas se auditan (`auth.access` / `denied`) en `services/api/src/api/core/deps.py`; verificado por HTTP.
- Backoffice: login (`/auth/login`) con token solo en memoria, cabecera Bearer en análisis y exportación, botón "Cerrar sesión", reescritura `/auth/:path*` en `next.config.ts`. Build de Next.js compilado sin errores.
- Prueba end-to-end del login a través de la reescritura de Next.js: 200 con credenciales válidas, 401 con inválidas, análisis y exportación 200 con token, 401 sin token. Las reescrituras se fijan al compilar (`next build`), por lo que `HEALTHCORE_API_URL` debe estar definido en el build.

### Decisiones

- Roles: `admin` y `user` acceden a incidencias y registros; basta con token válido (sin autorización por rol adicional).
- Catálogo: sin catálogo oficial; se mantienen las 5 categorías actuales.

### Pendiente

- HTTPS/transporte: pendiente hasta el despliegue y la aprobación de Cumplimiento.

### Hecho después (mismo día)

- HTTPS documentado como requisito explícito en `services/api/README.md` y `docs/ARQUITECTURA_PROPUESTA.md` (punto 5 de decisiones técnicas).
- `services/api/.env` y `services/api/db.json` dejan de estar en Git (ya estaban en `.gitignore`); se conservan en local. `SECRET_KEY` rotada (la anterior estaba versionada).
- Restaurados los `.pyc` trackeados que Python modificaba.
- Registrado un usuario de prueba en la base local y verificado el login.
- Prueba manual en backoffice (localhost:3000): login correcto y análisis de `scripts/incidents-HEALTHCORE.csv` con 100 registros leídos, 100 válidos, 0 inválidos.
- `POST /users` restringido a rol `admin` (router y README actualizados), aprobado por el desarrollador.
- Verificado `POST /users`: 403 con token de rol `user`, 201 con token de `admin` (usuario temporal borrado después, 204).
- Contraseña de `tatiana1986@correo.com` cambiada en la base local.
- `.env` antiguo de `42eb0ba` aceptado por el desarrollador (sin reescribir historial).
- Eliminado `docs/confirmacion_healthcore.pdf` (documento ficticio, no es aprobación).
- Sección "Alcance y seguridad" de `services/api/README.md` corregida: sin aprobación de Cumplimiento registrada y HTTPS no implementado.

### 28 Nov 2026 — PR #3 (AUTH-01): README del backend y merge con main

- Motivo del rechazo del profesor: "Hace falta el README en el backend para saber como ejecutarlo, no hay instrucciones de ningun tipo".
- `services/api/README.md` reescrito: instrucciones completas de instalacion (`uv sync`), configuracion obligatoria de `SECRET_KEY` en `.env`, `uv run python init_db.py`, `uv run seed`, arranque con `uv run uvicorn main:app --reload`, tabla de endpoints con su proteccion, ejemplos curl (registro, login, /auth/me, 401 sin token) y tests. Se documentan las dos APIs del directorio (proveedores con auth en la raiz; incidencias en `src/api/`).
- Merge de `main` (`6879d25`) en `feature/auth-api` resolviendo 5 conflictos: `.gitignore` (version completa de main + `.vscode/`), `services/api/.env.example` (conserva SECRET_KEY/ALGORITHM/ACCESS_TOKEN_EXPIRE_MINUTES), `main.py` (mensaje unico + bloque `__main__`), `pyproject.toml` (deps de auth: python-jose, python-dotenv, libpass[bcrypt], python-multipart>=0.0.9) y `uv.lock` regenerado con `uv lock`.
- `.venv` local sincronizado con `uv sync`; `libpass` confirmado como alias oficial de `passlib` (el import `passlib.hash` funciona).
- Verificacion: sintaxis OK (`compileall`), 15/15 tests con `PYTHONUTF8=1` (1 fallo preexistente en `main` por codificacion cp1252 de Windows, no relacionado), servidor real en puerto 8123: `/docs` 200, `/auth/login` y `/suppliers` sin token 401; flujo end-to-end OK (crear usuario 201, login 200, /auth/me 200 con token y 401 sin el, /users como user 403).
- `db.json` y `scripts/incidents-HEALTHCORE.csv` (renombrado a `incidents-healthcore.csv`) fuera del tracking donde correspondia; archivos locales conservados.

## 07 Dic 2026 — Correcciones de estructura del monorepo (feedback del instructor)

### Bloque 1 — README: comando seed → seed.py

- `services/api/README.md` línea 62: corregido `uv run seed` → `uv run seed.py`.
- Solo 1 aparición en el archivo, verificada con `grep`.
- Compilación Python (`compileall -q .`): exit code 0, sin errores.

### Bloque 2 — Unificación de carpetas del backoffice (`uis/backoffice`)

- Situación inicial: dos carpetas `app/` compitiendo:
  - `app/` (activa para Next.js): page.tsx (dashboard incidencias), layout.tsx, globals.css.
  - `src/app/` (ignorada por Next.js): page.tsx (proveedores), layout.tsx, globals.css, favicon.ico.
- Acciones realizadas:
  - Creada `app/suppliers/page.tsx` con la página de proveedores (ruta `/suppliers`).
  - `favicon.ico` copiado de `src/app/` → `app/`.
  - `globals.css` fusionado: añadido `@import "tailwindcss"` + `color-scheme: light` + `select` en regla de fuentes.
  - `layout.tsx` fusionado: añadidas clases `antialiased` en `<html>` y `min-h-full` en `<body>`.
  - Eliminada carpeta `src/` completa (solo contenía `app/`).
- `npx next build`: compilación exitosa, rutas generadas:
  ```
  Route (app)
  ┌ ○ /
  ├ ○ /_not-found
  └ ○ /suppliers
  ```
- No existían carpetas `auth/` en ninguna de las dos `app/` originales (las rutas `/auth/*` están por implementar).

### Bloque 3 — Organización de archivos de la raíz del monorepo

- **Landing movida** a `uis/landing/`:
  - `index.html`, `index.es.html`, `application.html`, `application.es.html`, `validation.js`.
- **Prompts históricos borrados** (revisados, sin secretos):
  - `prompt.md`, `prompttailwindccs.md`, `prompttraduciralespañol.md`.
- **NO se movieron** `package.json`, `package-lock.json` ni `tsconfig.json` de la raíz:
  - Los usa el directorio `src/` raíz (`demo.ts`, `types/`, `utils/`) — tienen el script `typecheck` y devDeps `tsx` + `typescript`.
- Rutas relativas verificadas: todos los archivos HTML y `validation.js` están en el mismo directorio (`uis/landing/`), sin enlaces rotos.

### Estado general

- ✅ `compileall`: exit code 0, sin errores.
- ✅ `npx next build`: compilación exitosa, rutas `/` y `/suppliers`.
- ✅ `git status --short`: solo aparecen cambios de los bloques 1-3, sin archivos extraños (`.env`, `db.json`, `node_modules`, `.next`).
- ⏳ **PENDIENTE: commit en main** (esperando confirmación del desarrollador).

### Pendiente (próximos pasos)

- Reestructuración del backend `services/api/` según `docs/ARQUITECTURA_PROPUESTA.md` (a la espera de merge del PR #5).

## Fecha: 7 de Diciembre, 2026

### ✅ Completado — Incident Manager (Full Stack)

#### Phase 1: Shared Package & Seed

- ✅ `packages/shared/python/healthcore_shared/catalogs.py` — Constants for categories (9), statuses (4), origins (3), branches (14), status transitions
- ✅ `packages/shared/python/healthcore_shared/models.py` — Incident dataclass with validation
- ✅ `services/api/src/api/incidents/db.py` — SQLite model with CHECK constraints, WAL mode, row_factory
- ✅ `scripts/seed_incidents.py` — Idempotent seed (snapshot-based), 94 valid/6 invalid records
- ✅ Refactored `scripts/analyze.py` to use shared package (15 tests passing)

#### Phase 2: Backend CRUD (FastAPI)

- ✅ `services/api/src/api/incidents/schemas.py` — Pydantic models (IncidentCreate, IncidentUpdateStatus, IncidentResponse, IncidentSummary, PaginatedIncidents)
- ✅ `services/api/src/api/incidents/crud.py` — CRUD functions with pagination, filters, status transition validation
- ✅ `services/api/src/api/incidents/router.py` — 7 endpoints (POST /analyze, GET /results/export, POST /, GET /, GET /summary, GET /{id}, PATCH /{id}/status)
- ✅ `services/api/main.py` — Wired incidents_router, global 500 handler
- ✅ 22 new CRUD tests + 15 existing = 37 tests passing

#### Phase 3: Frontend (Next.js)

- ✅ `uis/backoffice/app/layout.tsx` — Topbar navigation (Analizar, Incidencias, Nueva incidencia, Resumen, Proveedores)
- ✅ `uis/backoffice/app/page.tsx` — Dashboard with 5 cards
- ✅ `uis/backoffice/app/analyze/page.tsx` — CSV analysis UI (moved from page.tsx)
- ✅ `uis/backoffice/app/incidents/page.tsx` — List with 4 filters, table, inline status change
- ✅ `uis/backoffice/app/incidents/new/page.tsx` — Form with all fields, PHI warning, branch highlight
- ✅ `uis/backoffice/app/incidents/summary/page.tsx` — Summary metrics
- ✅ `uis/backoffice/app/globals.css` — CSS for all new components
- ✅ Frontend builds successfully (6 routes, no errors)

#### Phase 4: E2E Verification

- ✅ All 37 backend tests pass
- ✅ API running with 95 seeded records
- ✅ All 7 endpoints verified via curl
- ✅ 3 Playwright screenshots captured:
  - `screenshot-list.png` (234 KB) — List page with data table
  - `screenshot-summary.png` (15 KB) — Summary metrics
  - `screenshot-form.png` (66 KB) — New incident form with branch highlight
- ✅ Fixed: new incident form ID field (type="text" with placeholder "HC-9999")
- ✅ Fixed: landing page Spanish character encoding (ó, á)

### Architecture Decisions

- Shared package via `sys.path.insert` to `packages/shared/python/` (not pip install)
- GET /summary before GET /{id} (URL routing order matters in FastAPI)
- Global 500 handler returns `{"error": {"field": null, "message": "Something went wrong. Please try again."}}`
- Seed idempotency via snapshot: loads existing `(title, created_at)` pairs, skips matches

### Screenshot Locations

`screenshot-list.png` `screenshot-summary.png` `screenshot-form.png`
These 3 files are located in `services/api/tests/screenshots/`.

### Pendiente

- Esperar confirmación del desarrollador para commit.
- Ejecutar flujo de 4 pasos (AGENTS.md): add, commit, push, PR.
