"""Fixtures compartidos para todos los tests de la API HealthCore.

Cada test arranca con la base de datos vacía y la abandona igual.
La BD real del desarrollador se respalda en memoria al iniciar la sesión
de pytest y se restaura al finalizar, de modo que los datos de trabajo
nunca se pierden.
"""

import re
from pathlib import Path
from typing import Any, Optional

import pytest
from fastapi.testclient import TestClient

# ── Respaldo de la BD real del desarrollador ────────────────────────────
# pytest_sessionstart se ejecuta antes de cualquier import de la app,
# así que db.json está intacto cuando hacemos el respaldo.

_DB_PATH = Path("db.json").resolve()
_DB_BACKUP: bytes | None = None


def pytest_sessionstart() -> None:
    """Respalda db.json en memoria al arrancar la sesión de pytest.

    Los bytes se guardan antes de que la app importe TinyDB, para capturar
    el estado exacto que tenía el desarrollador. Al final de la sesión se
    restauran.
    """
    global _DB_BACKUP
    if _DB_PATH.exists():
        _DB_BACKUP = _DB_PATH.read_bytes()


def pytest_sessionfinish() -> None:
    """Restaura db.json desde el respaldo en memoria.

    Cierra la conexión de TinyDB, sobrescribe el archivo con los bytes
    originales (o lo borra si no existía antes) y deja el directorio
    exactamente como estaba.
    """
    # Import tardío: la app ya está cargada en la caché de módulos
    from app.core.database import db as _app_db

    _app_db.close()
    if _DB_BACKUP is not None:
        _DB_PATH.write_bytes(_DB_BACKUP)
    elif _DB_PATH.exists():
        _DB_PATH.unlink()


# ── Importamos la app DESPUÉS de definir el mecanismo de respaldo ──────
from app.main import app  # noqa: E402


# ── Helpers internos ────────────────────────────────────────────────────


def _clean_all_tables() -> None:
    """Vacía todas las tablas de db.json.

    Se usa en el fixture autouse para que cada test parta de un estado
    conocido, sin contaminación entre pruebas.
    """
    from app.core.database import db as _app_db

    for table_name in _app_db.tables():
        _app_db.table(table_name).truncate()


def extract_token_from_link(link: str) -> str:
    """Extrae el token JWT del parámetro ?token=... en un enlace de reseteo.

    Útil en tests de flujo completo: el captor de email devuelve el enlace
    y este helper extrae el token para pasarlo a /auth/reset-password.
    """
    match = re.search(r"token=([^&]+)", link)
    if not match:
        raise ValueError(f"No se encontró token en el enlace: {link}")
    return match.group(1)


# ── Fixtures ────────────────────────────────────────────────────────────


@pytest.fixture
def client() -> TestClient:
    """Cliente HTTP para testear los endpoints de la API.

    Se crea una instancia por test para evitar contaminación de estado
    entre pruebas. Usa TestClient de FastAPI sobre la app real, sin
    mockear la base de datos.
    """
    return TestClient(app)


@pytest.fixture(autouse=True)
def _clean_db_before_test() -> None:
    """Aislamiento de base de datos: vacía TODAS las tablas antes de cada test.

    Autouse — se ejecuta automáticamente en todos los tests sin necesidad
    de declararlo. Así cada prueba arranca con db.json vacío y ningún test
    hereda datos de otro, evitando falsos positivos o negativos por
    contaminación de estado.
    """
    _clean_all_tables()
    yield
    # No es necesario limpiar después: el siguiente test limpia antes


@pytest.fixture
def seed_user() -> Any:
    """Factory para crear usuarios de prueba.

    Uso típico:
        user = seed_user()                                      # valores por defecto
        user = seed_user(email="admin@hc.com", role="admin")    # personalizado

    create_user() asigna siempre role="user". Si se pide otro role,
    la factory lo actualiza directamente en la BD tras la creación.

    Devuelve un dict con todos los campos del usuario, incluyendo la
    clave 'password' en claro para poder hacer login después.
    """
    _created: list[dict[str, Any]] = []

    def _factory(
        email: str = "testuser@healthcore.com",
        password: str = "S3cur3P@ss!",
        full_name: str = "Test User",
        role: Optional[str] = None,
    ) -> dict[str, Any]:
        from app.auth.schemas import UserCreate
        from app.auth.users import create_user

        user_data = UserCreate(
            email=email,
            full_name=full_name,
            password=password,
        )
        user = create_user(user_data)

        # create_user asigna siempre role "user". Si el test necesita
        # otro rol (p.ej. "admin"), lo sobreescribimos en la BD.
        if role is not None and role != "user":
            from app.core.database import users_table

            users_table.update({"role": role}, doc_ids=[user["id"]])
            user["role"] = role

        # Guardamos la contraseña en claro para que el test pueda
        # llamar a /auth/login sin tener que conocer el hash.
        user["password"] = password
        _created.append(user)
        return user

    return _factory


@pytest.fixture
def auth_headers(client: TestClient, seed_user: Any) -> Any:
    """Cabecera HTTP Authorization: Bearer para un usuario autenticado.

    Uso típico:
        user = seed_user()
        headers = auth_headers()           # usa el usuario recién creado
        headers = auth_headers(user=otro)  # usa un usuario específico

    La primera llamada sin argumentos crea un usuario por defecto (si no
    existía ya) y lo cachea. Llamadas posteriores sin argumentos reutilizan
    el mismo usuario cacheado.
    """
    _default_user: Optional[dict[str, Any]] = None

    def _factory(user: Optional[dict[str, Any]] = None) -> dict[str, str]:
        nonlocal _default_user

        if user is None:
            if _default_user is None:
                _default_user = seed_user()
            target = _default_user
        else:
            target = user

        response = client.post(
            "/auth/login",
            data={"username": target["email"], "password": target["password"]},
        )
        assert response.status_code == 200, (
            f"No se pudo obtener token para {target['email']}: "
            f"{response.json()}"
        )
        token = response.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _factory


@pytest.fixture
def capture_reset_email(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, str]]:
    """Captura los emails de reseteo sin enviarlos por Resend.

    En lugar de llamar a la API de Resend (que requiere API key y conexión
    de red), esta fixture reemplaza send_reset_email por un captor que
    guarda el enlace generado en una lista y devuelve True.

    La lista devuelta contiene dicts con {"to": str, "link": str}. Los
    tests pueden extraer el token JWT del enlace con extract_token_from_link()
    para probar el flujo completo de reseteo sin depender del servicio
    externo.
    """
    captured: list[dict[str, str]] = []

    def _captor(to_email: str, reset_link: str) -> bool:
        captured.append({"to": to_email, "link": reset_link})
        return True

    monkeypatch.setattr("app.auth.router.send_reset_email", _captor)
    return captured
