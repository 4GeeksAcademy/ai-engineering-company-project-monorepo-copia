# Backend de HealthCore (`services/api`)

Este directorio contiene **dos APIs FastAPI**:

1. **API de Proveedores con autenticación** (`main.py`, raíz de este directorio) — proyecto _Securing the API: Authentication and Route Restriction in FastAPI_ (AUTH-01).
2. **API de análisis de incidencias** (`src/api/`) — proyecto de análisis de incidencias.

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

### Configurar la variable secreta (obligatorio)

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
```

El archivo `.env` está en `.gitignore` y **nunca se sube a GitHub**. Si intentas arrancar sin él, la API responde con:

```
RuntimeError: Configura SECRET_KEY en services/api/.env o en las variables de entorno antes de iniciar la API.
```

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
uv run uvicorn main:app --reload
```

- API: `http://127.0.0.1:8000`
- Documentación interactiva (Swagger): `http://127.0.0.1:8000/docs`

### Endpoints

| Método             | Ruta                       | Auth                  | Descripción                                                   |
| ------------------ | -------------------------- | --------------------- | ------------------------------------------------------------- |
| `POST`             | `/auth/login`              | No                    | Devuelve un `access_token` JWT (form: `username`, `password`) |
| `GET`              | `/auth/me`                 | Sí                    | Datos del usuario autenticado                                 |
| `POST`             | `/users`                   | No                    | Registra un usuario nuevo                                     |
| `GET`              | `/users`                   | Sí (solo `admin`)     | Lista usuarios                                                |
| `GET/PUT`          | `/users/{user_id}`         | Sí (propio o `admin`) | Lee/actualiza un usuario                                      |
| `GET/PUT`          | `/profiles/me`             | Sí                    | Lee/actualiza el perfil propio                                |
| `GET/POST`         | `/suppliers`               | Sí                    | Lista/crea proveedores                                        |
| `GET/PATCH/DELETE` | `/suppliers/{supplier_id}` | Sí                    | Consulta, actualiza o borra un proveedor                      |

**Restricción de rutas:** todas las rutas de `/suppliers`, `/profiles` y el acceso a usuarios exigen cabecera `Authorization: Bearer <token>`; sin token responden `401`, y un usuario sin rol `admin` recibe `403` al listar usuarios.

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
```

### Tests

Desde `services/api`, con el entorno instalado:

```bash
uv run python -m unittest discover -s tests -v
```

---

## 2. API de análisis de incidencias (`src/api/`)

Backend FastAPI para el análisis de incidencias. La API y el script `scripts/analyze.py` usan la misma lógica, en `src/api/incidents/analysis.py`.

**No requiere autenticación ni variables de entorno.**

### Instalación y arranque

Desde la raíz del repositorio:

```bash
cd services/api
uv sync
uv run uvicorn api.main:app --app-dir src --reload --host 127.0.0.1 --port 8000
```

La documentación interactiva está en `http://127.0.0.1:8000/docs`. El backoffice (`uis/backoffice`, puerto 3000) reenvía `/api/*` a esta API.

### Endpoints

- `POST /api/incidents/analyze`: recibe `file` como `multipart/form-data` (un CSV) y devuelve el resumen en JSON.
- `GET /api/incidents/results/export`: descarga `resultados_healthcore.csv` (columnas `metric,value,percentage`) con el último análisis correcto.

Errores: fichero ausente, vacío, sin extensión `.csv`, no UTF-8 o sin las columnas obligatorias devuelven `400` con un mensaje en español. Exportar antes de analizar devuelve `404`.

```bash
curl -F "file=@../../scripts/incidents-healthcore.csv" http://127.0.0.1:8000/api/incidents/analyze
curl -OJ http://127.0.0.1:8000/api/incidents/results/export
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
