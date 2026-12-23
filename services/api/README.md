# Backend de HealthCore (`services/api`)

Este directorio contiene el **backend FastAPI unificado** de HealthCore (`app.main:app`), que integra:

1. **API de Proveedores con autenticación** — login JWT, usuarios, perfiles y proveedores (`app/auth/`, `app/suppliers/`).
2. **API de análisis de incidencias** — análisis de CSV de incidencias (`app/incidents/`).

Ambos servicios se sirven desde una misma aplicación FastAPI en `app/main.py`.

---

## 1. API de Proveedores con autenticación (AUTH-01)

Backend FastAPI con login JWT, usuarios, perfiles y protección de rutas. Los datos se guardan en `db.json` con TinyDB.

### Requisitos

- Python 3.11 o posterior
- [uv](https://github.com/astral-sh/uv) (gestor de dependencias)

### Instalación

Desde la raíz del repositorio:

```bash
cd services/api
uv sync
```

### Configurar las variables de entorno (obligatorio)

La API **no arranca sin `SECRET_KEY`**. Copia la plantilla y genera tu propia clave:

```bash
cp .env.example .env
openssl rand -hex 32
```

Pega el valor generado como `SECRET_KEY` en el archivo `services/api/.env` (sin espacios ni comillas):

```
SECRET_KEY=<el valor generado>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
RESEND_API_KEY=<tu API key de Resend>
FRONTEND_URL=http://localhost:3000
```

El archivo `.env` está en `.gitignore` y **nunca se sube a GitHub**. Si intentas arrancar sin él, la API responde con:

```
RuntimeError: Configura SECRET_KEY en services/api/.env o en las variables de entorno antes de iniciar la API.
```

#### Variables de entorno adicionales

| Variable         | Obligatoria | Defecto                 | Descripción                                                                                                                                                        |
| ---------------- | ----------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `RESEND_API_KEY` | No          | —                       | API key de Resend para envío de correos electrónicos. Si no se configura, los enlaces de reseteo se muestran solo en los logs del servidor (útil para desarrollo). |
| `FRONTEND_URL`   | No          | `http://localhost:3000` | URL base del frontend. Se usa para construir el enlace de reseteo que se envía por email.                                                                          |

### Inicializar la base de datos

```bash
uv run python init_db.py
```

Esto crea localmente `db.json` con las tablas `suppliers`, `users` y `profiles`. Es seguro ejecutarlo varias veces.

Para cargar los 15 proveedores de ejemplo:

```bash
uv run seed.py
```

### Arrancar el servidor

```bash
uv run uvicorn app.main:app --reload
```

- API: `http://127.0.0.1:8000`
- Documentación interactiva (Swagger): `http://127.0.0.1:8000/docs`

### Endpoints

| Método             | Ruta                       | Auth                  | Descripción                                                             |
| ------------------ | -------------------------- | --------------------- | ----------------------------------------------------------------------- |
| `POST`             | `/auth/login`              | No                    | Devuelve un `access_token` JWT (form: `username`, `password`)           |
| `GET`              | `/auth/me`                 | Sí                    | Datos del usuario autenticado                                           |
| `POST`             | `/auth/forgot-password`    | No                    | Solicita enlace de reseteo. Siempre `200` (misma respuesta exista o no) |
| `POST`             | `/auth/reset-password`     | No                    | Cambia contraseña con token de un solo uso recibido por email           |
| `POST`             | `/auth/change-password`    | Sí                    | Cambia contraseña estando autenticado (requiere contraseña actual)      |
| `POST`             | `/users`                   | No                    | Registra un usuario nuevo                                               |
| `GET`              | `/users`                   | Sí (solo `admin`)     | Lista usuarios                                                          |
| `GET/PUT`          | `/users/{user_id}`         | Sí (propio o `admin`) | Lee/actualiza un usuario                                                |
| `GET/PUT`          | `/profiles/me`             | Sí                    | Lee/actualiza el perfil propio                                          |
| `GET/POST`         | `/suppliers`               | Sí                    | Lista/crea proveedores                                                  |
| `GET/PATCH/DELETE` | `/suppliers/{supplier_id}` | Sí                    | Consulta, actualiza o borra un proveedor                                |

**Restricción de rutas:** todas las rutas de `/suppliers`, `/profiles` y el acceso a usuarios exigen cabecera `Authorization: Bearer <token>`; sin token responden `401`, y un usuario sin rol `admin` recibe `403` al listar usuarios.

### Endpoints de reseteo de contraseña (AUTH-03)

#### `POST /auth/forgot-password`

Solicita un enlace de reseteo de contraseña. Por seguridad, **siempre responde `200`** con el mismo mensaje, exista o no el email.

**Request:**

```json
{
  "email": "usuario@healthcore.com"
}
```

**Response `200`:**

```json
{
  "message": "Si el email existe, recibirás un enlace de recuperación"
}
```

**Comportamiento:** Si el email existe, se genera un token JWT de un solo uso (válido 30 min) y se envía por email vía Resend. Si `RESEND_API_KEY` no está configurada, el enlace se muestra en los logs del servidor. Si el email no existe, no se realiza ninguna acción adicional.

#### `POST /auth/reset-password`

Cambia la contraseña usando un token de un solo uso recibido por email.

**Request:**

```json
{
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "new_password": "MiNuevaP@ss1"
}
```

**Response `200` (éxito):**

```json
{
  "message": "Contraseña restablecida correctamente"
}
```

**Response `400` (token inválido, expirado o ya usado):**

```json
{
  "detail": "Enlace inválido o expirado"
}
```

**Response `422` (validación):** Cuando `new_password` tiene menos de 8 caracteres.

**Reglas de validación:**

- `token`: string, obligatorio
- `new_password`: string, entre 8 y 128 caracteres
- El token es de **un solo uso**: usarlo dos veces devuelve `400`
- El token expira a los 30 minutos de haberse generado

#### `POST /auth/change-password`

Cambia la contraseña estando autenticado. Requiere la contraseña actual.

**Request:**

```json
{
  "current_password": "MiActualP@ss1",
  "new_password": "MiNuevaP@ss1"
}
```

**Headers:** `Authorization: Bearer <token>`

**Response `200` (éxito):**

```json
{
  "message": "Contraseña actualizada correctamente"
}
```

**Response `400` (contraseña actual incorrecta):**

```json
{
  "detail": "La contraseña actual no es correcta"
}
```

**Response `401` (sin token o token inválido):** FastAPI devuelve `401` automáticamente.

### Cómo probar el flujo de reseteo

1. Asegúrate de tener un usuario registrado (ver ejemplo con curl abajo).
2. Solicita el reseteo: `POST /auth/forgot-password` con el email del usuario.
3. Si `RESEND_API_KEY` no está configurada, busca en los logs del servidor una línea como:
   ```
   Resend respondió 403 al enviar email a usuario@healthcore.com. Link: http://localhost:3000/auth/reset-password?token=TOKEN_JWT
   ```
4. Copia el token JWT de esa URL y úsalo en `POST /auth/reset-password`.
5. Inicia sesión con la nueva contraseña en `POST /auth/login`.
6. Verifica que usar el **mismo token** otra vez devuelve `400` (one-time use).

### Ejemplo de uso con curl

```bash
# 1. Registrar usuario
curl -X POST http://127.0.0.1:8000/users \
  -H "Content-Type: application/json" \
  -d '{"email":"ana@healthcore.com","full_name":"Ana García","password":"Secreta123!"}'

# 2. Iniciar sesión
curl -X POST http://127.0.0.1:8000/auth/login \
  -d "username=ana@healthcore.com&password=Secreta123!"

# 3. Usar el token (pega el valor devuelto en access_token)
curl http://127.0.0.1:8000/auth/me \
  -H "Authorization: Bearer <TU_TOKEN>"

# 4. Sin token -> 401 Unauthorized
curl -i http://127.0.0.1:8000/suppliers

# 5. Solicitar reseteo de contraseña (siempre 200)
curl -X POST http://127.0.0.1:8000/auth/forgot-password \
  -H "Content-Type: application/json" \
  -d '{"email":"ana@healthcore.com"}'

# 6. Cambiar contraseña estando autenticado
curl -X POST http://127.0.0.1:8000/auth/change-password \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <TU_TOKEN>" \
  -d '{"current_password":"Secreta123!","new_password":"MiNuevaP@ss1"}'

# 7. Resetear contraseña con token (obtenido del email o logs)
curl -X POST http://127.0.0.1:8000/auth/reset-password \
  -H "Content-Type: application/json" \
  -d '{"token":"<TOKEN_DEL_EMAIL>","new_password":"MiNuevaP@ss1"}'
```

### Tests

Desde `services/api`, con el entorno instalado:

```bash
uv run python -m unittest discover -s tests -v
```

---

## 3. Hito 5 — Inventario de insumos médicos

Módulo de inventario para la gestión de insumos médicos con doble base de datos:

- **TinyDB (`db.json`)** — Autenticación y usuarios (legado, sin cambios).
- **SQLModel + SQLite/PostgreSQL** — Entidades de inventario con esquema relacional.

### Arquitectura de archivos

```
app/
├── core/
│   └── database.py        # Dos motores: TinyDB (auth) + SQLAlchemy (inventario)
├── models.py              # SQLModel: MedicalSupply, SupplyDelivery, SupplyConsumption
├── schemas.py             # Pydantic v2: schemas de request/response con Literal types
└── routers/
    └── inventory.py       # 6 endpoints bajo /inventory
seed_inventory.py          # Datos semilla con stocks netos exactos del briefing
tests/
└── test_inventory.py      # 9 tests automatizados
```

### Entidades

| Entidad             | Tabla                 | Descripción                         |
| ------------------- | --------------------- | ----------------------------------- |
| `MedicalSupply`     | `medical_supplies`    | Catálogo de insumos (SKU único)     |
| `SupplyDelivery`    | `supply_deliveries`   | Recepciones / entradas a inventario |
| `SupplyConsumption` | `supply_consumptions` | Consumos / mermas / salidas         |

### Endpoints

| Método | Ruta                         | Auth | Descripción                                                    |
| ------ | ---------------------------- | ---- | -------------------------------------------------------------- |
| GET    | `/inventory/products`        | Sí   | Lista todos los insumos con `current_stock` calculado          |
| POST   | `/inventory/products`        | Sí   | Crea un nuevo insumo (SKU duplicado → 409)                     |
| GET    | `/inventory/products/{id}`   | Sí   | Detalle de un insumo con `current_stock`                       |
| POST   | `/inventory/orders/inbound`  | Sí   | Registra una recepción (aumenta stock)                         |
| POST   | `/inventory/orders/outbound` | Sí   | Registra un consumo o merma (valida stock → 400 si excede)     |
| GET    | `/inventory/orders`          | Sí   | Historial unificado de movimientos (deliveries + consumptions) |

### Reglas de negocio implementadas

- **`current_stock` calculado**: `SUM(deliveries) - SUM(consumptions)`, no es un campo persistente.
- **Stock negativo rechazado**: outbound con cantidad > stock disponible responde `400` con mensaje descriptivo **antes de persistir**.
- **Validación estricta con `Literal` types**: `consumption_type` solo acepta `clinical_use` o `expiry_waste`; categorías, unidades y países validados → `422` automático.
- **SKU único**: crear un producto con SKU existente responde `409`.
- **`user_uuid` desde JWT**: se extrae del token, no del cuerpo de la petición.
- **`datetime` con zona horaria**: `created_at` usa `datetime.now(timezone.utc)` (timezone-aware) para compatibilidad con SQLModel.

### Stocks netos del briefing

| SKU          | Insumo                           | Deliveries | Consumptions | Neto |
| ------------ | -------------------------------- | ---------: | -----------: | ---: |
| HCR-PPE-001  | Guantes de nitrilo (caja de 100) |        100 |           40 |   60 |
| HCR-PPE-002  | Mascarilla quirúrgica (pack 50)  |         50 |           20 |   30 |
| HCR-WND-001  | Apósito adhesivo para heridas    |         30 |           10 |   20 |
| HCR-DIAG-001 | Test rápido de estreptococo      |         60 |            0 |   60 |
| HCR-DIAG-002 | Tiras reactivas glucemia (50)    |         50 |           50 |    0 |
| HCR-MED-001  | Solución salina 0,9% 500ml       |        100 |           80 |   20 |

### Ejecutar el seed

```bash
cd services/api
uv run python seed_inventory.py
```

El script es **idempotente**: si los SKUs ya existen, no duplica datos. Crea el usuario `inventario.demo@healthcore.com` (password: `HealthCore-2026!`) si no existe.

### Tests automatizados

```bash
cd services/api
uv run python -m pytest tests/test_inventory.py -v
```

9 tests que cubren: listado con stock correcto, 401 sin token, 400 por stock excedido (con verificación de que el stock no cambia), 422 por `consumption_type` inválido, 201 en consumo válido (stock disminuye), 201 en recepción válida (stock aumenta), 409 por SKU duplicado, y 404 por `supply_id` inexistente tanto en inbound como outbound.

### Configurar PostgreSQL / Supabase

La variable `DATABASE_URL` en `services/api/.env` determina la base de datos del inventario:

| Valor                                 | Efecto                                               |
| ------------------------------------- | ---------------------------------------------------- |
| Vacío o no definido                   | SQLite local (`healthcore_inventory.db`, desarrollo) |
| `postgresql://user:pass@host:port/db` | PostgreSQL (producción)                              |

Para conectar con Supabase:

1. Ve a **Supabase → Connect → Direct → Transaction pooler**.
2. Copia la URI (formato `postgresql://postgres.xxxxx:password@aws-0-region.pooler.supabase.com:6543/postgres`).
3. Pégala en `services/api/.env`:

   ```env
   DATABASE_URL=postgresql://postgres.xxxxx:password@aws-0-region.pooler.supabase.com:6543/postgres
   ```

4. Ejecuta el seed para crear las tablas y cargar los datos.

> **Nunca subas `.env` a GitHub** (está en `.gitignore`).

---

## 4. API de análisis de incidencias (integrada en `app.main:app`)

El análisis de incidencias ya no es una API separada. Los endpoints `/api/incidents/analyze` y `/api/incidents/results/export` se sirven desde la aplicación unificada `app.main:app` (módulo `app/incidents/`).

**Requiere autenticación** (token JWT Bearer en cabecera). Sin token el endpoint responde `401`.

```bash
# Obtener token
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -d "username=admin@healthcore.com&password=Admin123!" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Analizar CSV
curl -s -X POST http://127.0.0.1:8000/api/incidents/analyze \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@incidents-healthcore.csv" | python3 -m json.tool

# Exportar resultados
curl -s http://127.0.0.1:8000/api/incidents/results/export \
  -H "Authorization: Bearer $TOKEN"
```

### Instalación y arranque

Desde la raíz del repositorio:

```bash
cd services/api
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

La documentación interactiva está en `http://127.0.0.1:8000/docs`. El backoffice (`uis/backoffice`, puerto 3000) reenvía `/api/*` a esta API.

### Endpoints

- `POST /api/incidents/analyze`: recibe `file` como `multipart/form-data` (un CSV) y devuelve el resumen en JSON.
- `GET /api/incidents/results/export`: descarga `resultados_healthcore.csv` (columnas `metric,value,percentage`) con el último análisis correcto.

Errores: fichero ausente, vacío, sin extensión `.csv`, no UTF-8 o sin las columnas obligatorias devuelven `400` con un mensaje en español. Exportar antes de analizar devuelve `404`.

```bash
curl -s -X POST http://127.0.0.1:8000/api/incidents/analyze \
  -F "file=@../../scripts/incidents-healthcore.csv" | python3 -m json.tool
```

El último resultado vive en memoria y se pierde al reiniciar el proceso; ejecútalo con un único worker.

### Script de línea de comandos

Desde la raíz del repositorio:

```bash
python scripts/analyze.py scripts/incidents-healthcore.csv
```

Al final pregunta `Export results to CSV? [y / n]`; con `y` guarda `results.csv`.

### Esquema del CSV

Codificación UTF-8, separador coma y fila de encabezado. Briefing completo en `scripts/incidents-BRIEFING.es.md`.

- **Campos:** `incident_id`, `date`, `clinic_id`, `country`, `category`, `description`, `status`, `patient_id`, `satisfaction_score` (obligatorio solo si `status` es `CLOSED`).
- **Clínicas:** `US-TX-01`, `US-TX-02`, `US-TX-03`, `US-FL-01`, `US-FL-02`, `US-FL-03`, `US-GA-01`, `US-GA-02`, `US-GA-03` (US); `UK-LON-01`, `UK-LON-02`, `UK-MAN-01` (UK). `country` debe coincidir con la clínica.
- **Categorías:** `APPOINTMENT`, `BILLING`, `CLINICAL_CARE`, `ACCESSIBILITY`, `ADMINISTRATIVE`.
- **Estados:** `OPEN`, `CLOSED`, `DISCARDED`.

### Registros inválidos

Se cuentan por regla y se excluyen del análisis: `clinic_id` faltante o inválido; país que no coincide con la clínica; categoría faltante o inválida; descripción vacía o de menos de 5 caracteres; `patient_id` ausente o fuera del formato `PAT-XXXXXX`; caso `CLOSED` sin puntaje; puntaje fuera de 1–5. Además se cuentan estados no válidos y filas con columnas de más.

### Privacidad

`patient_id` es información protegida (HIPAA / UK GDPR). Nunca se imprime, registra ni exporta; solo se informan conteos por regla. Las llamadas se registran en `services/api/audit.log` (ignorado por Git), sin contenido del CSV.

### Resultado esperado con el fichero de prueba

100 registros: 94 válidos y 6 inválidos (1 por regla); satisfacción media 3.58.
