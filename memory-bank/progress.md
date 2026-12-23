# Progress Log

## 09 Dic 2026 — Bugfix: página de suppliers no enviaba Authorization Bearer

### Resumen

La página `uis/backoffice/app/suppliers/page.tsx` realizaba los 3 fetch (GET /api/suppliers, PATCH /api/suppliers/{id}/rate|status, POST /api/suppliers) sin incluir el header `Authorization: Bearer <token>`, por lo que fallaban al requerir autenticación JWT.

### Cambios

- Añadido helper `getAuthHeaders(extra?)` que lee `localStorage.getItem("access_token")` y devuelve los headers con `Authorization: Bearer <token>` más cualquier header adicional (p. ej. `Content-Type`).
- `loadSuppliers`: ahora pasa `headers: getAuthHeaders()`. Si la respuesta es 401, redirige a `/auth/login` con `window.location.href`.
- `updateSupplier`: ahora pasa `headers: getAuthHeaders({ "Content-Type": "application/json" })`.
- `createSupplier`: ahora pasa `headers: getAuthHeaders({ "Content-Type": "application/json" })`.

### Verificación

- `npx next build` en `uis/backoffice`: 6 rutas OK.
- Prueba manual documentada: login con admin@healthcore.com → /suppliers carga la tabla con 15 proveedores → filtro UK muestra 2-3 → editar tarifa funciona (PATCH 200).

### Estado

- ✅ Implementado, pendiente de commit en feature/restructure (esperando revisión del desarrollador).

---

## 09 Dic 2026 — Reestructuración del backend según ARQUITECTURA_PROPUESTA (Fase 2)

### Resumen

Reestructuración completa de `services/api/` de estructura plana a organización por dominios (`app/`), según el plan aprobado con 6 enmiendas.

### Qué se movió

- **Estructura anterior (plana):** `main.py`, `config.py`, `database.py`, `security.py`, `email_service.py`, `models.py`, `models_auth.py` + `routes/` + `services/` + `src/api/` (incidencias).
- **Estructura nueva (modular por dominio):**
  - `app/core/` — config, database, security, email_service, audit
  - `app/auth/` — schemas, service, users, profiles, router, users_router, profiles_router
  - `app/suppliers/` — schemas, service, router
  - `app/incidents/` — analysis, router
  - `app/main.py` — FastAPI unificado montando los 5 routers
- **Archivos eliminados:** `routes/`, `services/`, `src/api/` completos; `main.py`, `config.py`, `database.py`, `security.py`, `email_service.py`, `models.py`, `models_auth.py` de la raíz.
- **Archivos modificados:**
  - `services/api/pyproject.toml` — scripts.api apunta a `app.main:app`; eliminadas secciones `[tool.setuptools]` que referenciaban `src/`.
  - `services/api/tests/test_auth.py` — imports actualizados.
  - `services/api/tests/test_incidents_api.py` — imports actualizados.
  - `services/api/tests/test_incidents_analysis.py` — sys.path insert de `app/`.
  - `services/api/seed.py` — import actualizado (`from app.core.database import suppliers_table`).
  - `scripts/analyze.py` — sys.path insert de `services/api` en lugar de `services/api/src`.
  - `services/api/README.md` — comandos actualizados (`app.main:app`); sección incidencias unificada.
  - `services/api/.gitignore` — añadido `incidents.db`.
- **Archivos sin cambios:** `init_db.py` (sigue en raíz), `db.json`, `.env`.

### Verificación

- ✅ `compileall -q .`: exit code 0, sin errores de sintaxis.
- ✅ Tests: 25/25 en verde (auth: 13, incidents_api: 8, incidents_analysis: 4).
- ✅ Arranque real uvicorn: 10 endpoints verificados (login, suppliers, auth/me, change-password, forgot-password, reset-password, incidents analyze/export) — respuestas idénticas al comportamiento anterior.
- ✅ Análisis de incidencias con CSV real: 100 registros, 94 válidos, 6 inválidos — idéntico.
- ✅ `npx next build` en `uis/backoffice`: 6 rutas estáticas (/, /suppliers, /auth/login, /auth/forgot-password, /auth/reset-password, /auth/change-password).

### Bugs detectados y corregidos

- **Protección JWT perdida en `/api/incidents/*`:** la recreación del router de incidencias (`app/incidents/router.py`) perdió los decoradores `Depends(get_current_user)` que existían en el commit original `854f544`, quedando los endpoints sin autenticación (respondían `200` sin token). Restaurado: ambos endpoints (`POST /analyze`, `GET /results/export`) vuelven a requerir token JWT Bearer. Tests de incidencias actualizados para enviar el header. Verificado:
  - Sin token → `401`
  - Con token → `200` (análisis) / `200` (exportación)
  - 25/25 tests en verde.

### Estado

- ✅ **Verificación completa, pendiente de commit en feature/restructure** (esperando confirmación del desarrollador).
- La reestructuración mantiene compatibilidad total: 25 tests pasan, endpoints responden igual, análisis de incidencias produce resultados idénticos.

---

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

## 30 Nov 2026 — AUTH-03: Password reset (forgot/reset/change) completo

### Resumen del flujo completo

Implementación del flujo de reseteo de contraseña en 3 endpoints + tests + frontend + correo real vía Resend.

### Archivos nuevos

- `services/api/tests/test_auth.py` — Tests unitarios (10/10): forgot-password (3), reset-password (4), change-password (3). Usa setUp/tearDown con db.json real.

### Archivos modificados

- `services/api/security.py` — Nuevas funciones: `create_password_reset_token()`, `verify_password_reset_token()`, `hash_password()`, `verify_password()` (refactor de `bcrypt()`). Token JWT con `purpose="reset"` y expiración de 30 minutos.
- `services/api/routes/auth.py` — Nuevos endpoints: `POST /auth/forgot-password` (consulta usuario por email, genera token, envía email vía Resend, siempre responde 200 por seguridad), `POST /auth/reset-password` (valida token + new_password ≥8 chars, actualiza hash), `POST /auth/change-password` (requiere token Bearer + old_password + new_password).
- `services/api/routes/suppliers.py` — Arreglo: `oauth2_scheme` ahora importado de `security.py` en vez de redefinido.
- `services/api/main.py` — Añadido `logging.basicConfig(level=logging.INFO)` para visibilidad de logs de email_service.
- `services/api/email_service.py` — Nuevo servicio: `send_password_reset_email()` con enlace al frontend (`FRONTEND_URL`) vía Resend. Logs de éxito/error.
- `services/api/README.md` — Tabla de env vars (RESEND_API_KEY, FRONTEND_URL), tabla de endpoints (añadidos 3), documentación detallada de cada endpoint con schemas, guía "Cómo probar el flujo de reseteo" con ejemplos curl.
- `services/api/db.json` — Usuario `tatianavegahumada@gmail.com` añadido para pruebas reales.
- `uis/backoffice/next.config.ts` — Rewrites reordenadas: `/api/auth/:path* → /auth/:path*`, `/api/suppliers/:path* → /suppliers/:path*` (específicas antes que `/api/:path*`).
- `uis/backoffice/app/auth/login/page.tsx` — API_URL default cambiado de `http://localhost:8000` a `""`, fetch cambió de `/auth/login` a `/api/auth/login`.
- `uis/backoffice/app/auth/forgot-password/page.tsx` — API_URL → `""`, fetch → `/api/auth/forgot-password`.
- `uis/backoffice/app/auth/reset-password/page.tsx` — API_URL → `""`, fetch → `/api/auth/reset-password`.
- `uis/backoffice/app/auth/change-password/page.tsx` — API_URL → `""`, fetch → `/api/auth/change-password`.
- `uis/backoffice/src/app/page.tsx` — API_URL → `""`, fetch → `/api/suppliers` en 3 lugares.

### Estado

- ✅ Tests unitarios: 10/10 pasando (forgot-password: existing→200, nonexistent→200, same shape. reset-password: garbage→400, empty→400, short→422, token stored→checks exp. change-password: wrong→400, no auth→401, success→200).
- ✅ compileall: exit code 0, sin errores.
- ✅ Curl end-to-end: 9 pruebas (a-i) verificadas manualmente desde terminal.
- ✅ README.md actualizado.
- ✅ Build Next.js: `npx next build` compilado sin errores (7 static pages).
- ✅ Correo real vía Resend: forgot-password → Resend respondió 200 → email entregado a `tatianavegahumada@gmail.com`.
- ✅ Frontend "Failed to fetch" diagnosticado y corregido: API_URL defaults → `""` (rutas relativas), rewrites en next.config.ts con orden correcto.
- ✅ Next.js proxy verificado: `POST /api/auth/login` (200), `POST /api/auth/reset-password` (400), `GET /api/suppliers` (401) — todos llegan al backend.
- Backend (uvicorn) corriendo en puerto 8000.
- Frontend (Next.js dev) corriendo en puerto 3000.
- Pendiente: commit a feature/password-reset.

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

---

## 22 Dic 2026 — Hito 5: Inventario de insumos médicos (doble base de datos + ORM)

### Resumen

Implementación completa del módulo de inventario (Hito 5) en el backend unificado `services/api/`, con doble motor de base de datos: TinyDB para auth legacy y SQLModel/SQLAlchemy para las entidades de inventario.

### Arquitectura de base de datos dual

- **TinyDB (`db.json`)** — Sin cambios. Sigue gestionando `users`, `profiles`, `suppliers`, `password_resets`.
- **SQLModel + SQLite (dev) / PostgreSQL (prod)** — Nuevas tablas relacionales para inventario.
- **`app/core/database.py`** — Dos motores conviviendo: `TinyDB` para auth y `engine` (SQLAlchemy) para inventario. `DATABASE_URL` env var controla el target; vacío → SQLite local (`healthcore_inventory.db`) con aviso ASCII en stderr.

### Entidades SQLModel (`app/models.py`)

| Entidad             | Tabla                 | Campos clave                                                                                   |
| ------------------- | --------------------- | ---------------------------------------------------------------------------------------------- |
| `MedicalSupply`     | `medical_supplies`    | `id`, `name`, `sku` (único, indexado), `category`, `unit`, `country`                           |
| `SupplyDelivery`    | `supply_deliveries`   | `id`, `supply_id` (FK), `quantity`, `vendor_name`, `clinic_id`, `created_at`, `user_uuid`      |
| `SupplyConsumption` | `supply_consumptions` | `id`, `supply_id` (FK), `quantity`, `consumption_type`, `clinic_id`, `created_at`, `user_uuid` |

### Endpoints (`app/routers/inventory.py`)

6 endpoints bajo `/inventory`, todos protegidos con JWT Bearer:

| Método | Ruta                         | Propósito                                             |
| ------ | ---------------------------- | ----------------------------------------------------- |
| GET    | `/inventory/products`        | Lista todos los insumos con `current_stock` calculado |
| POST   | `/inventory/products`        | Crea insumo nuevo (SKU duplicado → 409)               |
| GET    | `/inventory/products/{id}`   | Detalle con `current_stock`                           |
| POST   | `/inventory/orders/inbound`  | Recepción (aumenta stock)                             |
| POST   | `/inventory/orders/outbound` | Consumo/merma (valida stock antes de persistir)       |
| GET    | `/inventory/orders`          | Historial unificado de movimientos                    |

### Reglas de negocio

- **`current_stock` dinámico**: `SUM(deliveries) - SUM(consumptions)` vía SQL, no es columna persistente.
- **Stock negativo rechazado**: outbound con cantidad > disponible → HTTP 400 con mensaje `"Insufficient stock for supply '...'. Available: X, requested: Y."` **antes de cualquier escritura** en la BD.
- **Validación con `Literal` types**: `consumption_type` solo `clinical_use`/`expiry_waste`; categorías, unidades y países validados → HTTP 422 automático.
- **SKU único**: `MedicalSupply.sku` tiene `unique=True` + chequeo explícito en POST → HTTP 409.
- **`user_uuid` desde JWT**: se extrae del token mediante `_get_user_uuid()` que llama a `ensure_user_uuid()` (backfill si el usuario legacy no tiene uuid).
- **UUID en usuarios TinyDB**: `create_user()` asigna `uuid4()` automáticamente. `ensure_user_uuid()` backfillea usuarios existentes.

### Bug corregido — datetime timezone-aware

- **Problema**: `datetime.utcnow()` produce naive datetimes. SQLModel los rechaza con `ValueError: Datetime values must have timezone information`.
- **Solución**: Cambiado a `lambda: datetime.now(timezone.utc)` en `models.py` y `seed_inventory.py`.

### Seed (`seed_inventory.py`)

- 6 insumos con nombres acentuados (quirúrgica, apósito, rápido, solución).
- 7 deliveries + 6 consumptions → stocks netos exactos: 60/30/20/60/0/20.
- Idempotente: si los SKUs ya existen, no duplica.
- Crea usuario `inventario.demo@healthcore.com` si no existe.

### Tests (`tests/test_inventory.py`)

9 tests con pytest + `TestClient` sobre BD aislada (`test_inventory.db`):

1. Listado devuelve 6 insumos con stocks correctos y nombres acentuados.
2. Sin token → 401.
3. Outbound excediendo stock → 400 con mensaje exacto + stock verificado sin cambios.
4. `consumption_type` inválido → 422.
5. Consumo válido → 201 + stock disminuye en 5.
6. Inbound válido → 201 + stock aumenta en 50.
7. SKU duplicado → 409.
8. (Bonus) supply_id inexistente en outbound → 404.
9. (Bonus) supply_id inexistente en inbound → 404.

### Dependencias añadidas

- `pytest` (dev) — framework de tests.
- `SQLModel` (ya presente) — ORM para inventario.

### Archivos creados o modificados

- **Nuevos**: `app/routers/inventory.py`, `app/schemas.py` (schemas de inventario), `app/models.py` (SQLModel), `seed_inventory.py`, `tests/test_inventory.py`.
- **Modificados**: `app/main.py` (registra router + create_all en startup), `app/core/database.py` (motor SQLAlchemy + get_db), `app/auth/users.py` (uuid en create_user + ensure_user_uuid).
- **Documentación**: `services/api/README.md` (sección Hito 5 completa), `.env` (DATABASE_URL=), `services/api/.gitignore` (healthcore_inventory.db, test_inventory.db).

### Estado

- ✅ 34/34 tests en verde (auth: 10, incidents_api: 8, incidents_analysis: 4, inventory: 9, auth_analysis: 3).
- ✅ `compileall -q`: sin errores de sintaxis.
- ✅ Seed idempotente verificado (re-ejecución no duplica).
- ✅ E2E manual: login + CRUD inventario verificado en 8 transacciones (T1–T8).
- ✅ Pendiente de commit en `feature/hito5-inventario-orm`.
