"""Tests del endpoint POST /users — registro de usuarios.

Verifica creación, normalización de email, límites de contraseña
y detección de duplicados.
"""

from jose import jwt

from app.core.config import ALGORITHM, SECRET_KEY
from app.core.database import profiles_table, users_table


class TestRegisterHappyPath:
    """Registro exitoso con datos completos y solo obligatorios."""

    def test_datos_validos_devuelve_201(self, client, seed_user):
        """POST /users con datos completos → 201 con id, email, full_name,
        role='user', created_at."""
        payload = {
            "email": "a@b.com",
            "full_name": "Ana",
            "password": "S3cur3P@ss!",
            "name": "Ana García",
            "phone": "555-1234",
            "address": "Calle 1",
        }
        resp = client.post("/users", json=payload)
        assert resp.status_code == 201
        body = resp.json()
        assert body["email"] == "a@b.com"
        assert body["full_name"] == "Ana"
        assert body["role"] == "user"
        assert "id" in body
        assert "created_at" in body

    def test_usuario_guardado_tiene_hash_no_password_en_claro(self, client):
        """En la BD el campo hashed_password existe y NO es igual a la
        contraseña en claro (está hasheada con bcrypt)."""
        payload = {
            "email": "b@c.com",
            "full_name": "Bob",
            "password": "S3cur3P@ss!",
        }
        client.post("/users", json=payload)

        user = users_table.get(doc_id=1)
        assert user is not None
        assert "hashed_password" in user
        assert user["hashed_password"] != "S3cur3P@ss!"
        # El hash bcrypt comienza con $2b$
        assert user["hashed_password"].startswith("$2b$")

    def test_usuario_guardado_tiene_role_user(self, client):
        """El role asignado por defecto es 'user'."""
        payload = {
            "email": "c@d.com",
            "full_name": "Carl",
            "password": "S3cur3P@ss!",
        }
        resp = client.post("/users", json=payload)
        assert resp.json()["role"] == "user"

        user = users_table.get(doc_id=1)
        assert user["role"] == "user"

    def test_registro_crea_perfil_asociado(self, client):
        """Al crear un usuario se crea automáticamente un perfil en
        profiles_table con el mismo user_id."""
        payload = {
            "email": "d@e.com",
            "full_name": "Diana",
            "password": "S3cur3P@ss!",
        }
        resp = client.post("/users", json=payload)
        user_id = resp.json()["id"]

        profile = profiles_table.get(doc_id=1)
        assert profile is not None
        assert profile["user_id"] == user_id
        # Si no se envía name explícito, se usa full_name
        assert profile["name"] == "Diana"

    def test_registro_con_solo_obligatorios_es_201(self, client):
        """POST /users con solo email, full_name y password → 201.
        El perfil se crea con name = full_name."""
        payload = {
            "email": "e@f.com",
            "full_name": "Eva",
            "password": "S3cur3P@ss!",
        }
        resp = client.post("/users", json=payload)
        assert resp.status_code == 201
        assert resp.json()["full_name"] == "Eva"


class TestRegisterBoundary:
    """Casos límite: normalización de email y frontera de longitud."""

    def test_email_con_mayusculas_se_normaliza_a_minusculas(self, client):
        """Email 'QA@HealthCore.COM' se guarda como 'qa@healthcore.com'."""
        payload = {
            "email": "QA@HealthCore.COM",
            "full_name": "QA Tester",
            "password": "S3cur3P@ss!",
        }
        resp = client.post("/users", json=payload)
        assert resp.status_code == 201
        assert resp.json()["email"] == "qa@healthcore.com"

        user = users_table.get(doc_id=1)
        assert user["email"] == "qa@healthcore.com"

    def test_password_de_exactamente_8_caracteres_es_valida(self, client):
        """Contraseña de 8 caracteres (límite inferior) → 201."""
        payload = {
            "email": "f@g.com",
            "full_name": "Fabi",
            "password": "Abcd1234",
        }
        resp = client.post("/users", json=payload)
        assert resp.status_code == 201


class TestRegisterFailure:
    """Modos de fallo: duplicados y validaciones Pydantic."""

    def test_email_duplicado_con_distinta_capitalizacion_devuelve_409(self, client):
        """Registrar 'Test@Hc.com' y luego 'test@hc.com' → segundo 409."""
        payload1 = {
            "email": "Test@Hc.com",
            "full_name": "Primero",
            "password": "S3cur3P@ss!",
        }
        resp1 = client.post("/users", json=payload1)
        assert resp1.status_code == 201

        payload2 = {
            "email": "test@hc.com",
            "full_name": "Segundo",
            "password": "S3cur3P@ss!",
        }
        resp2 = client.post("/users", json=payload2)
        assert resp2.status_code == 409
        assert "email" in resp2.json()["detail"].lower()

    def test_password_de_7_caracteres_devuelve_422(self, client):
        """Contraseña de 7 caracteres (por debajo del mínimo) → 422."""
        payload = {
            "email": "g@h.com",
            "full_name": "Gabi",
            "password": "1234567",
        }
        resp = client.post("/users", json=payload)
        assert resp.status_code == 422

    def test_email_sin_arroba_devuelve_422(self, client):
        """Email sin '@' no pasa la validación de EmailStr → 422."""
        payload = {
            "email": "no-es-email",
            "full_name": "Hugo",
            "password": "S3cur3P@ss!",
        }
        resp = client.post("/users", json=payload)
        assert resp.status_code == 422
