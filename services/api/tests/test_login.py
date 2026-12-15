"""Tests del endpoint POST /auth/login — autenticación de usuarios.

Verifica credenciales correctas, normalización de email (o su ausencia),
contraseña literal, y que los mensajes de error no filtren qué campo
es incorrecto.
"""

from jose import jwt

from app.core.config import ALGORITHM, SECRET_KEY


class TestLoginHappyPath:
    """Login exitoso con credenciales correctas."""

    def test_login_correcto_devuelve_200_y_token_valido(self, client, seed_user):
        """POST /auth/login con credenciales correctas → 200.
        El access_token decodifica con sub = str(id del usuario)."""
        user = seed_user()
        resp = client.post(
            "/auth/login",
            data={"username": user["email"], "password": user["password"]},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "access_token" in body
        assert body["token_type"] == "bearer"

        payload = jwt.decode(
            body["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
        assert payload["sub"] == str(user["id"])


class TestLoginBoundary:
    """Casos límite: capitalización del email y espacios en contraseña."""

    def test_login_email_en_mayusculas_con_password_correcta(self, client, seed_user):
        """Login con email en MAYÚSCULAS. create_user normaliza el email a
        minúsculas (strip().lower()), pero login NO normaliza, por lo que
        get_user_by_email no encuentra el email con mayúsculas.

        ⚠️ Este test FALLARÁ mientras login() no aplique strip().lower()
        sobre form_data.username antes de buscar en la BD.
        """
        user = seed_user()
        resp = client.post(
            "/auth/login",
            data={
                "username": user["email"].upper(),
                "password": user["password"],
            },
        )
        # Mientras login no normalice, esto será 401 en lugar de 200
        assert resp.status_code == 200, (
            f"Se esperaba 200 (login normaliza email), se obtuvo {resp.status_code}. "
            "Causa raíz: login() en app/auth/router.py usa form_data.username "
            "directamente sin strip().lower(), pero create_user() guarda el email "
            "normalizado. La búsqueda exacta falla."
        )

    def test_password_con_espacios_al_final_devuelve_401(self, client, seed_user):
        """Contraseña con espacios al final. La contraseña se guardó sin
        espacios, pero al enviarla con espacios no coincide el hash → 401.
        Los espacios NO se recortan: la contraseña es literal."""
        user = seed_user()
        resp = client.post(
            "/auth/login",
            data={
                "username": user["email"],
                "password": user["password"] + "  ",
            },
        )
        assert resp.status_code == 401


class TestLoginFailure:
    """Modos de fallo: contraseña incorrecta, email inexistente y mensajes
    de error idénticos (sin enumeración de usuarios)."""

    def test_password_incorrecta_devuelve_401(self, client, seed_user):
        """Contraseña incorrecta → 401 con detail específico."""
        user = seed_user()
        resp = client.post(
            "/auth/login",
            data={"username": user["email"], "password": "wrong"},
        )
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Email o contraseña incorrectos"

    def test_email_inexistente_devuelve_401_con_mismo_detail(self, client, seed_user):
        """Email que no existe en la BD → 401 con el MISMO detail que
        contraseña incorrecta, para no revelar qué usuarios existen."""
        # Creamos un usuario para asegurar que el mensaje no varíe
        seed_user()
        resp = client.post(
            "/auth/login",
            data={"username": "nobody@nowhere.com", "password": "S3cur3P@ss!"},
        )
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Email o contraseña incorrectos"

    def test_detail_identico_entre_password_incorrecta_y_email_inexistente(self, client, seed_user):
        """Los mensajes de error para contraseña incorrecta y email
        inexistente son exactamente iguales."""
        user = seed_user()

        resp_wrong_password = client.post(
            "/auth/login",
            data={"username": user["email"], "password": "wrong"},
        )
        resp_wrong_email = client.post(
            "/auth/login",
            data={"username": "ghost@example.com", "password": user["password"]},
        )

        assert resp_wrong_password.status_code == 401
        assert resp_wrong_email.status_code == 401
        assert resp_wrong_password.json()[
            "detail"] == resp_wrong_email.json()["detail"]
