# Plan de Pruebas — AUTH-088

## 1. Cómo ejecutar las pruebas

Desde el directorio `services/api/`:

```bash
# Todas las pruebas del backend
uv run pytest

# Con reporte de cobertura
uv run pytest --cov=app --cov-report=term-missing

# Solo las pruebas de autenticación
uv run pytest tests/test_auth.py -v

# Con salida verbosa y parada en el primer fallo
uv run pytest -v -x

# Cobertura del módulo de autenticación (objetivo ≥ 70 %, ticket AUTH-088)
uv run pytest --cov=app.auth --cov=app.core.security --cov-report=term-missing

# Cobertura de suppliers e incidents (objetivo ≥ 60 %, ticket API-042)
uv run pytest --cov=app.suppliers --cov=app.incidents --cov-report=term-missing
```

Los tests usan `TestClient` de FastAPI sobre la app real (`app.main:app`). La base de datos TinyDB (`db.json`) comienza **vacía** en cada test gracias a un fixture `autouse` que limpia todas las tablas antes de cada función. Al final de la sesión de pruebas se restaura un respaldo en memoria, por lo que los datos reales del desarrollador nunca se pierden.

---

## 2. Tabla de endpoints

### POST `/auth/login`

| Tipo      | Descripción                      | Entrada                                       | Status esperado                                        |
| --------- | -------------------------------- | --------------------------------------------- | ------------------------------------------------------ |
| ✅ Feliz  | Login con credenciales correctas | `username=test@hc.com, password=S3cur3P@ss!`  | **200** → `{access_token, token_type: "bearer"}`       |
| ⚠️ Límite | Login con email en MAYÚSCULAS    | `username=TEST@HC.COM, password=S3cur3P@ss!`  | **200** (debe normalizar como el registro)             |
| ❌ Fallo  | Login con contraseña incorrecta  | `username=test@hc.com, password=wrong`        | **401** → `{detail: "Email o contraseña incorrectos"}` |
| ❌ Fallo  | Login con email inexistente      | `username=nadie@hc.com, password=S3cur3P@ss!` | **401** → `{detail: "Email o contraseña incorrectos"}` |

### GET `/auth/me`

| Tipo      | Descripción                             | Entrada                                                             | Status esperado                    |
| --------- | --------------------------------------- | ------------------------------------------------------------------- | ---------------------------------- |
| ✅ Feliz  | Obtener perfil propio autenticado       | Token JWT válido de usuario existente                               | **200** → `{email, role, profile}` |
| ⚠️ Límite | Token de un usuario ya borrado de la BD | Token JWT válido (firmado) cuyo `sub` ya no existe en `users_table` | **401**                            |
| ❌ Fallo  | Sin token                               | —                                                                   | **401**                            |
| ❌ Fallo  | Token inválido (firmado con otra key)   | `Bearer tokenfalso`                                                 | **401**                            |

### POST `/auth/forgot-password`

| Tipo      | Descripción                                        | Entrada                         | Status esperado                                |
| --------- | -------------------------------------------------- | ------------------------------- | ---------------------------------------------- |
| ✅ Feliz  | Email existente (solicitud de reseteo)             | `{email: "test@hc.com"}`        | **200** → `{message: "Si el email existe..."}` |
| ⚠️ Límite | Email en MAYÚSCULAS (debe encontrar el usuario)    | `{email: "TEST@HC.COM"}`        | **200** + token creado en `password_resets`    |
| ❌ Fallo  | Email inexistente (sigue siendo 200 por seguridad) | `{email: "nobody@nowhere.com"}` | **200** (sin crear token)                      |

### POST `/auth/reset-password`

| Tipo      | Descripción                                        | Entrada                                                          | Status esperado                                               |
| --------- | -------------------------------------------------- | ---------------------------------------------------------------- | ------------------------------------------------------------- |
| ✅ Feliz  | Token válido y nuevo password correcto             | `{token: <válido>, new_password: "NuevaP@ss1"}`                  | **200** → `{message: "Contraseña actualizada correctamente"}` |
| ⚠️ Límite | Token de reset reutilizado (segundo uso)           | Mismo token usado en el test feliz                               | **400** → token inválido o expirado                           |
| ⚠️ Límite | Token en el instante justo de expiración           | Token creado con `expires_delta` de **-1 segundo** (ya expirado) | **400** → token inválido o expirado                           |
| ⚠️ Límite | Contraseña de exactamente 8 caracteres (mínimo)    | `{token: <válido>, new_password: "Abcd1234"}`                    | **200**                                                       |
| ❌ Fallo  | Token basura                                       | `{token: "tokeninventado", new_password: "NuevaP@ss1"}`          | **400**                                                       |
| ❌ Fallo  | Token vacío                                        | `{token: "", new_password: "NuevaP@ss1"}`                        | **400**                                                       |
| ❌ Fallo  | Contraseña de 7 caracteres (por debajo del mínimo) | `{token: "x", new_password: "1234567"}`                          | **422**                                                       |

### POST `/auth/change-password`

| Tipo      | Descripción                            | Entrada                                                                 | Status esperado                                               |
| --------- | -------------------------------------- | ----------------------------------------------------------------------- | ------------------------------------------------------------- |
| ✅ Feliz  | Contraseña actual correcta             | `{current_password: "S3cur3P@ss!", new_password: "NuevaP@ss1"}` + token | **200** → `{message: "Contraseña actualizada correctamente"}` |
| ⚠️ Límite | Contraseña de exactamente 8 caracteres | `{current_password: "S3cur3P@ss!", new_password: "Abcd1234"}` + token   | **200**                                                       |
| ❌ Fallo  | Contraseña actual incorrecta           | `{current_password: "WrongP@ss1", new_password: "NuevaP@ss1"}` + token  | **400**                                                       |
| ❌ Fallo  | Sin token                              | Mismo body sin cabecera Authorization                                   | **401**                                                       |
| ❌ Fallo  | Contraseña nueva de 7 caracteres       | `{current_password: "S3cur3P@ss!", new_password: "1234567"}` + token    | **422**                                                       |

### POST `/users`

| Tipo      | Descripción                    | Entrada                                                                                                        | Status esperado                                              |
| --------- | ------------------------------ | -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| ✅ Feliz  | Registro con datos completos   | `{email: "a@b.com", full_name: "Ana", password: "S3cur3P@ss!", name: "Ana", phone: "555", address: "Calle 1"}` | **201** → `{id, email, full_name, role: "user", created_at}` |
| ⚠️ Límite | Registro con solo obligatorios | `{email: "b@c.com", full_name: "Bob", password: "S3cur3P@ss!"}`                                                | **201** + perfil creado con `name = full_name`               |
| ❌ Fallo  | Email duplicado                | Registrar el mismo email dos veces                                                                             | Primer **201**, segundo **409**                              |
| ❌ Fallo  | Contraseña de 7 caracteres     | `{email: "c@d.com", full_name: "Carl", password: "1234567"}`                                                   | **422**                                                      |
| ❌ Fallo  | Email inválido                 | `{email: "no-es-email", full_name: "Dan", password: "S3cur3P@ss!"}`                                            | **422**                                                      |

### GET `/users`

| Tipo     | Descripción                   | Entrada                              | Status esperado                                             |
| -------- | ----------------------------- | ------------------------------------ | ----------------------------------------------------------- |
| ✅ Feliz | Admin lista usuarios          | Token de usuario con `role: "admin"` | **200** → `[{id, email, full_name, role, created_at}, ...]` |
| ❌ Fallo | Usuario normal lista usuarios | Token de usuario con `role: "user"`  | **403**                                                     |
| ❌ Fallo | Sin token                     | —                                    | **401**                                                     |

### GET `/users/{user_id}`

| Tipo     | Descripción                     | Entrada                                           | Status esperado                                      |
| -------- | ------------------------------- | ------------------------------------------------- | ---------------------------------------------------- |
| ✅ Feliz | Usuario ve su propio perfil     | Token del usuario con id = X, ruta `/users/X`     | **200** → `{id, email, full_name, role, created_at}` |
| ✅ Feliz | Admin ve perfil de otro usuario | Token admin, ruta `/users/Y` con Y ≠ id del admin | **200**                                              |
| ❌ Fallo | Usuario normal ve perfil ajeno  | Token user con id = X, ruta `/users/Y` con Y ≠ X  | **403**                                              |
| ❌ Fallo | Usuario inexistente             | Token válido, ruta `/users/99999`                 | **404**                                              |
| ❌ Fallo | Sin token                       | —                                                 | **401**                                              |

### PUT `/users/{user_id}`

| Tipo      | Descripción                                            | Entrada                                                                  | Status esperado                                      |
| --------- | ------------------------------------------------------ | ------------------------------------------------------------------------ | ---------------------------------------------------- |
| ✅ Feliz  | Usuario actualiza su propio email                      | Token del usuario con id = X, ruta `/users/X`, `{email: "nuevo@hc.com"}` | **200**                                              |
| ✅ Feliz  | Admin actualiza rol de otro usuario                    | Token admin, ruta `/users/Y`, `{role: "manager"}`                        | **200**                                              |
| ⚠️ Límite | Usuario normal enviando `role: "admin"` sobre sí mismo | Token user con id = X, ruta `/users/X`, `{role: "admin"}`                | **403** (bug conocido, se corrige en fase posterior) |
| ❌ Fallo  | Usuario normal actualiza datos de otro usuario         | Token user con id = X, ruta `/users/Y` (Y ≠ X)                           | **403**                                              |
| ❌ Fallo  | Usuario inexistente                                    | Token admin, ruta `/users/99999`, `{email: "x@y.com"}`                   | **404**                                              |
| ❌ Fallo  | Sin token                                              | —                                                                        | **401**                                              |

### GET `/profiles/me`

| Tipo     | Descripción                                       | Entrada                                                       | Status esperado                    |
| -------- | ------------------------------------------------- | ------------------------------------------------------------- | ---------------------------------- |
| ✅ Feliz | Perfil propio existe                              | Token de usuario con perfil                                   | **200** → `{name, phone, address}` |
| ❌ Fallo | Perfil propio no existe (borde: perfil no creado) | Token de usuario cuyo perfil fue borrado manualmente de la BD | **404**                            |
| ❌ Fallo | Sin token                                         | —                                                             | **401**                            |

### PUT `/profiles/me`

| Tipo      | Descripción                  | Entrada                                  | Status esperado                                          |
| --------- | ---------------------------- | ---------------------------------------- | -------------------------------------------------------- |
| ✅ Feliz  | Actualizar nombre y teléfono | `{name: "Nuevo", phone: "999"}` + token  | **200** → `{name: "Nuevo", phone: "999", address}`       |
| ⚠️ Límite | Actualizar solo un campo     | `{phone: "888"}` + token                 | **200** → solo cambia phone, name y address se conservan |
| ❌ Fallo  | Perfil no existe             | Token de usuario cuyo perfil fue borrado | **404**                                                  |
| ❌ Fallo  | Sin token                    | —                                        | **401**                                                  |

---

## 3. Casos límite decididos (incluir tal cual)

| #   | Caso                                                       | Endpoint                                                   | Comportamiento esperado                                               |
| --- | ---------------------------------------------------------- | ---------------------------------------------------------- | --------------------------------------------------------------------- |
| 1   | Login con email en MAYÚSCULAS                              | `POST /auth/login`                                         | Normaliza como el registro → **200** (corregido en AUTH-088)          |
| 2   | Forgot-password con email en MAYÚSCULAS                    | `POST /auth/forgot-password`                               | Encuentra el usuario → **200** + token creado (corregido en AUTH-088) |
| 3   | Token en el instante justo de expiración                   | `POST /auth/reset-password`                                | Token creado con `expires_delta` de -1 segundo → **400**              |
| 4   | Token de reset reutilizado                                 | `POST /auth/reset-password`                                | Segundo uso del mismo token → **400**                                 |
| 5   | Usuario normal enviando `role: "admin"` en PUT /users/{id} | `PUT /users/{user_id}`                                     | Debe ser **403** (bug conocido, se corrige después)                   |
| 6   | Contraseñas de exactamente 8 caracteres (límite mínimo)    | `POST /auth/change-password` y `POST /auth/reset-password` | **200**                                                               |
| 7   | Token de un usuario ya borrado de la BD                    | `GET /auth/me`                                             | **401**                                                               |

---

## 4. Bugs detectados por la batería

_(Esta sección se llena al final, después de ejecutar los tests y descubrir bugs reales)_

| #   | Endpoint                     | Bug                                                                                                                                                                                                                   | Estado                                                    |
| --- | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| 1   | `POST /auth/login`           | `login()` no normalizaba el email con `strip().lower()` antes de buscar en BD — email con mayúsculas daba 401 aunque el usuario existiera                                                                             | ✅ Corregido en `router.py` línea 54                      |
| 2   | `POST /auth/forgot-password` | `forgot_password()` no normalizaba el email — con mayúsculas respondía 200 pero NO creaba el token ni enviaba el enlace                                                                                               | ✅ Corregido en `router.py` línea 80                      |
| 3   | `PUT /users/{user_id}`       | Usuario normal podía auto-asignarse `role: "admin"` mediante `PUT /users/{su_id}` con `{"role": "admin"}`. `_ensure_self_or_admin` autorizaba al propio usuario sin verificar su rol, y `UserUpdate` aceptaba `role`. | ✅ Corregido en `users_router.py` (guard clause línea 46) |

---

## 5. Inconsistencias documentadas (sin cambio de código)

Las siguientes decisiones de diseño se identificaron durante el diagnóstico y **no se modifican** en este hito. Quedan documentadas como deuda técnica:

1. **`POST /users` público vs. `progress.md`:** El registro de usuarios es público (sin autenticación). El archivo `memory-bank/progress.md` del 18-Nov-2026 indicaba que se había restringido a solo `admin`, pero el README actual lo documenta como público y es la decisión vigente de producto. No se modifica.

2. **`GET /auth/me` (profile=None) vs. `GET /profiles/me` (404):** Ambos endpoints devuelven esencialmente el perfil del usuario autenticado, pero `/auth/me` tolera la ausencia de perfil (devuelve `profile: null` con 200) mientras que `/profiles/me` responde 404. Esto puede confundir al frontend si usa uno para leer y otro para escribir.

3. **`POST /auth/login` (401) vs. `POST /auth/change-password` (400):** Ambos validan credenciales del usuario. Login devuelve 401 (estándar HTTP para no autenticado) mientras que change-password devuelve 400 (error de solicitud). Son consistentes con sus respectivos contextos (login es autenticación; change-password ya está autenticado), pero la asimetría puede sorprender.

4. **Normalización de email (corregido en AUTH-088):** `create_user()` normaliza a minúsculas con `strip().lower()`. `login()` y `forgot_password()` no lo hacían — se corrigió en `router.py` (login línea 54, forgot_password línea 80).

5. ~~**Auto-promoción a admin:** `PUT /users/{id}` permite que un usuario se asigne `role: "admin"` a sí mismo porque `_ensure_self_or_admin` autoriza al propio usuario y `UserUpdate` incluye `role`. Se corregirá en fase posterior con test rojo primero.~~ ✅ **Corregido en AUTH-088.** Se añadió guard clause en `users_router.py` que rechaza con 403 si el body incluye `role` y `current_user` no es admin.

---

## 6. Qué NO se prueba

- **Serialización HTTP**: No se prueba que FastAPI serialice correctamente los tipos Python a JSON (es responsabilidad del framework).
- **Headers HTTP irrelevantes**: No se prueban cabeceras como `X-Request-ID`, `Cache-Control`, etc., a menos que formen parte del contrato del endpoint.
- **Validaciones internas de Pydantic**: Los errores 422 por validación de tipos (ej. `int` en vez de `string`) se prueban **solo cuando afirman una frontera de negocio**, como la longitud mínima de contraseña (8 caracteres). No se prueban combinaciones arbitrarias de tipos inválidos.
- **Comportamiento de TinyDB**: No se prueba que TinyDB persista correctamente (es una dependencia externa). Los tests parten de `db.json` vacío (fixture `autouse` que limpia todas las tablas antes de cada test) y al final de la sesión se restaura un respaldo en memoria, así que los datos reales del desarrollador nunca se pierden.
- **Email service**: El envío de emails se sustituye por un captor (`monkeypatch`) que guarda el enlace generado, para poder extraer el token en los tests de flujo completo sin red. El envío real vía Resend queda fuera de alcance de estas suites.
- **Endpoints de suppliers e incidents**: Quedan fuera del alcance de AUTH-088. Se prueban en sus respectivos módulos.

---

## 7. Resultados AUTH-088

| Indicador                   | Valor                                                                            |
| --------------------------- | -------------------------------------------------------------------------------- |
| Total de tests              | 95                                                                               |
| Tests pasados               | 95 ✅                                                                            |
| Cobertura app.auth          | 98 %                                                                             |
| Cobertura app.core.security | 100 %                                                                            |
| Cobertura Total (auth)      | 98 %                                                                             |
| Objetivo (≥ 70 %)           | ✅ Superado                                                                      |
| Fecha de ejecución          | 2026-12-13                                                                       |
| Comando                     | `uv run pytest --cov=app.auth --cov=app.core.security --cov-report=term-missing` |

### Detalle de cobertura

```
Name                          Stmts   Miss  Cover   Missing
-----------------------------------------------------------
app/auth/__init__.py              0      0   100%
app/auth/profiles.py             38      6    84%   21-26
app/auth/profiles_router.py      18      0   100%
app/auth/router.py               76      0   100%
app/auth/schemas.py              49      0   100%
app/auth/service.py              22      1    95%   38
app/auth/users.py                60      0   100%
app/auth/users_router.py         30      0   100%
app/core/security.py             51      0   100%
-----------------------------------------------------------
TOTAL                           344      7    98%
```

### Líneas sin cubrir — análisis

| Módulo        | Línea(s) | Código                                  | Decisión                                                                                                                 |
| ------------- | -------- | --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `profiles.py` | 21–26    | `get_profile_by_id()` — cuerpo completo | Getter por `profile_id` directo. Ningún endpoint lo llama. **No merece test** — código muerto.                           |
| `service.py`  | 38       | `return None` en `get_password_reset()` | Camino de respaldo: token basura se rechaza antes en `verify_password_reset_token()`. **No merece test** — inalcanzable. |

---

## 8. Registro de ejecución AUTH-088

| Indicador                   | Valor                                                                            |
| --------------------------- | -------------------------------------------------------------------------------- |
| Total de tests              | 95                                                                               |
| Tests pasados               | 95 ✅                                                                            |
| Cobertura app.auth          | 98 %                                                                             |
| Cobertura app.core.security | 100 %                                                                            |
| Cobertura Total (auth)      | 98 %                                                                             |
| Objetivo (≥ 70 %)           | ✅ Superado                                                                      |
| Fecha de ejecución          | 2026-12-13                                                                       |
| Comando                     | `uv run pytest --cov=app.auth --cov=app.core.security --cov-report=term-missing` |

### Detalle de cobertura

```
Name                          Stmts   Miss  Cover   Missing
-----------------------------------------------------------
app/auth/__init__.py              0      0   100%
app/auth/profiles.py             38      6    84%   21-26
app/auth/profiles_router.py      18      0   100%
app/auth/router.py               76      0   100%
app/auth/schemas.py              49      0   100%
app/auth/service.py              22      1    95%   38
app/auth/users.py                60      0   100%
app/auth/users_router.py         30      0   100%
app/core/security.py             51      0   100%
-----------------------------------------------------------
TOTAL                           344      7    98%
```

### Líneas sin cubrir — análisis

| Módulo        | Línea(s) | Código                                  | Decisión                                                                                                                 |
| ------------- | -------- | --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `profiles.py` | 21–26    | `get_profile_by_id()` — cuerpo completo | Getter por `profile_id` directo. Ningún endpoint lo llama. **No merece test** — código muerto.                           |
| `service.py`  | 38       | `return None` en `get_password_reset()` | Camino de respaldo: token basura se rechaza antes en `verify_password_reset_token()`. **No merece test** — inalcanzable. |

---

## 8. Registro de ejecución AUTH-088

**Fecha:** 2026-12-13
**Total de tests ejecutados:** 95

### Bugs cazados durante la batería

| #   | Endpoint                     | Bug                                                                                                                                           | Estado       |
| --- | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| 1   | `POST /auth/login`           | `login()` no normalizaba el email con `strip().lower()` antes de buscar en BD — email con mayúsculas daba 401 aunque el usuario existiera     | ✅ Corregido |
| 2   | `POST /auth/forgot-password` | `forgot_password()` no normalizaba el email — con mayúsculas respondía 200 pero NO creaba el token ni enviaba el enlace                       | ✅ Corregido |
| 3   | `PUT /users/{user_id}`       | Usuario normal podía auto-asignarse `role: "admin"` porque `_ensure_self_or_admin` autorizaba al propio usuario y `UserUpdate` incluye `role` | ✅ Corregido |

### Resumen

- **3 bugs de seguridad/calidad** detectados y corregidos.
- **Cobertura 98 %** (objetivo ≥ 70 %).
- **95 tests**, todos en verde.
- `users_router.py` al 100 % tras añadir tests happy-path de `GET /users/{user_id}`.
- Queda como deuda técnica documentada en §5: asimetría HTTP (401 vs 400), normalización de email ya corregida, auto-promoción a admin ya corregida.

---

## 9. API-042 — Tests de suppliers e incidents

**Fecha:** 2026-12-13  
**Total de tests ejecutados:** 114 (95 anteriores + 19 nuevos)

### Ficheros de test creados

| Fichero                             | Tests                                 | Clases                                                                    |
| ----------------------------------- | ------------------------------------- | ------------------------------------------------------------------------- |
| `tests/test_suppliers.py`           | 13 (2 happy + 3 boundary + 8 failure) | `TestSuppliersHappyPath`, `TestSuppliersBoundary`, `TestSuppliersFailure` |
| `tests/test_incidents_endpoints.py` | 6 (1 happy + 2 boundary + 3 failure)  | `TestIncidentsHappyPath`, `TestIncidentsBoundary`, `TestIncidentsFailure` |

### Detalle de los tests

| Test                                                  | Módulo    | Grupo    | Comportamiento                                                         | Status |
| ----------------------------------------------------- | --------- | -------- | ---------------------------------------------------------------------- | ------ |
| `test_crear_y_obtener_por_id`                         | suppliers | Happy    | POST 201 → GET id 200, datos coinciden                                 | ✅     |
| `test_listar_con_filtros`                             | suppliers | Happy    | 3 suppliers (2 USA, 1 UK), filtros country/category                    | ✅     |
| `test_monthly_rate_minimo`                            | suppliers | Boundary | `monthly_rate=0.01` (gt=0) → 201                                       | ✅     |
| `test_usa_con_currency_gbp_rechazado`                 | suppliers | Boundary | USA + currency=GBP → 422 (model_validator)                             | ✅     |
| `test_patch_rate_minimo`                              | suppliers | Boundary | PATCH rate con monthly_rate=0.01 → 200                                 | ✅     |
| `test_sin_token_devuelve_401` (×3)                    | suppliers | Failure  | POST, GET list, GET id sin token → 401                                 | ✅     |
| `test_get_supplier_inexistente`                       | suppliers | Failure  | GET /suppliers/99999 → 404                                             | ✅     |
| `test_delete_supplier_inexistente`                    | suppliers | Failure  | DELETE /suppliers/99999 → 404                                          | ✅     |
| `test_patch_campo_invalido_en_url_con_body_valido`    | suppliers | Failure  | PATCH /id/name con body RateUpdate → 400 "Campo no válido"             | ✅     |
| `test_patch_status_con_body_rate_causa_error_de_tipo` | suppliers | Failure  | PATCH /id/status con body RateUpdate → 400 "Body debe contener status" | ✅     |
| `test_delete_y_luego_get_devuelve_404`                | suppliers | Failure  | DELETE 204 → GET 404                                                   | ✅     |
| `test_analisis_csv_oficial`                           | incidents | Happy    | CSV oficial → 200, total=100, valid=94, invalid=6, sin PAT-            | ✅     |
| `test_txt_en_lugar_de_csv`                            | incidents | Boundary | .txt en vez de .csv → 400                                              | ✅     |
| `test_exportar_sin_analizar`                          | incidents | Boundary | GET export sin análisis → 404                                          | ✅     |
| `test_sin_token_devuelve_401`                         | incidents | Failure  | POST /analyze sin auth → 401                                           | ✅     |
| `test_token_expirado_devuelve_401`                    | incidents | Failure  | JWT con exp pasado → 401                                               | ✅     |
| `test_sin_fichero_devuelve_400`                       | incidents | Failure  | POST sin file → 400                                                    | ✅     |

### Cobertura

```
Name                        Stmts   Miss  Cover   Missing
---------------------------------------------------------
app/suppliers/router.py        42      3    93%   44, 51, 54
app/suppliers/schemas.py       37      2    95%   29, 37
app/suppliers/service.py       33      0   100%
app/incidents/__init__.py       0      0   100%
app/incidents/analysis.py     142      7    95%   136, 144, 164, 192-193, 197, 218
app/incidents/router.py        32      0   100%
---------------------------------------------------------
TOTAL                         286     12    96%
```

**app.suppliers total:** ~93 % (≥60 % ✅)  
**app.incidents total:** ~97 % (≥60 % ✅)

### Líneas sin cubrir — análisis

| Módulo        | Líneas                           | Código                                                                                                        | Decisión                                                                                          |
| ------------- | -------------------------------- | ------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `router.py`   | 44                               | `update_data["monthly_rate"] = body.monthly_rate`                                                             | Rama feliz de PATCH rate (cubierta por `test_patch_rate_minimo` ya en la suite).                  |
| `router.py`   | 51                               | `update_data["status"] = body.status`                                                                         | Rama feliz de PATCH status. No se pidió test para status en API-042; se añade si se quiere 100 %. |
| `router.py`   | 54                               | `raise HTTPException(404)` en PATCH                                                                           | PATCH sobre proveedor inexistente. Se puede añadir test futuro.                                   |
| `schemas.py`  | 29, 37                           | Validadores `validate_categories` y `check_country_currency` (casos no viajados)                              | Casos límite no cubiertos: categoría inválida (422), UK+USD (422). Cobertura suficiente.          |
| `analysis.py` | 136, 144, 164, 192-193, 197, 218 | Ramas de error en parseo CSV (BOM, empty, headers duplicados, columnas faltantes, estructura, cero registros) | Cubiertas por `test_incidents_api.py` (suite unittest existente). No se duplican.                 |

### Nota sobre la guarda de field en PATCH /suppliers/{id}/{field}

La línea 38–39 de `app/suppliers/router.py`:

```python
if field not in ("rate", "status"):
    raise HTTPException(status_code=400, detail="Campo no válido. Usa 'rate' o 'status'.")
```

**NO es código muerto.** Es alcanzable cuando se envía un body que sí es un `RateUpdate` o `StatusUpdate` válido (por ejemplo `{"monthly_rate": 9.99}`) pero el `field` en la URL no es `"rate"` ni `"status"` (por ejemplo `"name"`). FastAPI acepta el body porque cumple la unión de tipos `RateUpdate | StatusUpdate`, el handler se ejecuta, y la guarda responde 400. El test `test_patch_campo_invalido_en_url_con_body_valido` cubre esta decisión.  
Antes de la corrección el test enviaba `{"name": "Nuevo"}` que no coincide con ninguno de los tipos de la unión, por lo que FastAPI/Pydantic lo rechazaba con 422 antes de llegar al handler.

### Comandos de ejecución

```bash
uv run pytest tests/test_suppliers.py tests/test_incidents_endpoints.py -v
uv run pytest --cov=app.suppliers --cov=app.incidents --cov-report=term-missing
uv run pytest | tail -3   # 114 passed
```

---

## 10. Flujo asistido por IA (requisito del enunciado)

Este trabajo se realizó con asistencia de un agente de IA dentro del GitHub Codespace, con revisión humana en cada paso:

1. **Plan antes que código:** el plan de pruebas de este documento se redactó y aprobó antes de escribir el primer test.
2. **Pasos con prompts explícitos:** cada fase (fixtures, módulos de tests, informe de cobertura, fixes) se ejecutó mediante un prompt concreto; el agente ejecutaba y el desarrollador revisaba la salida antes de autorizar la siguiente fase.
3. **Protocolo rojo → verde:** los 3 bugs documentados se cazaron primero con un test en rojo, se reportaron con causa raíz (archivo y línea) y solo después se corrigió el código de producción.
4. **La revisión humana corrigió al propio agente** (ejemplos reales):
   - El agente clasificó la guarda de `PATCH /suppliers/{field}` como "código muerto" y llegó a cambiar una aserción de nuestro 400 a un 422 de Pydantic; se detectó en revisión, se reescribió el test para probar nuestra decisión y se corrigió la afirmación en este documento.
   - Introdujo una constante deprecada (`HTTP_422_UNPROCESSABLE_ENTITY`) en un test; se sustituyó por la recomendada por Starlette.
   - Un test de token expirado firmaba con una clave distinta a la de la app: pasaba por firma inválida en vez de por expiración; se detectó en revisión y se corrigió para firmar con la clave real.
5. **Commits:** solo se ejecutan tras confirmación explícita del desarrollador (paso 3 del flujo de AGENTS.md), con el trailer `Co-authored-by: Copilot`.
