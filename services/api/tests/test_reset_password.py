"""Tests para POST /auth/reset-password.

Verifica el flujo completo de reseteo: forgot-password → extraer token
→ reset → login con contraseña nueva. También casos límite: token
reutilizado, expirado, basura, vacío y contraseña corta.
"""

from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from tinydb import TinyDB

from app.core.config import ALGORITHM, SECRET_KEY
from app.core.database import password_resets_table
from app.auth.service import _hash_token


class TestResetPassword:
    """POST /auth/reset-password — Cambiar contraseña con token de reseteo."""

    def test_feliz_flujo_completo_login_con_nueva_password(
        self, client, seed_user, capture_reset_email
    ):
        """Flujo completo: forgot → extraer token → reset → login con
        nueva contraseña da 200 y con la vieja da 401.
        """
        user = seed_user()

        # 1. forgot-password
        resp_forgot = client.post(
            "/auth/forgot-password", json={"email": user["email"]}
        )
        assert resp_forgot.status_code == 200
        assert len(capture_reset_email) == 1

        # 2. Extraer token del link capturado
        from conftest import extract_token_from_link

        link = capture_reset_email[0]["link"]
        token = extract_token_from_link(link)

        # 3. reset-password con contraseña nueva
        nueva_password = "NuevaP@ss1"
        resp_reset = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": nueva_password},
        )
        assert resp_reset.status_code == 200
        assert resp_reset.json()["message"] == "Contraseña actualizada correctamente"

        # 4. Login con la NUEVA contraseña → 200
        resp_login_new = client.post(
            "/auth/login",
            data={"username": user["email"], "password": nueva_password},
        )
        assert resp_login_new.status_code == 200
        assert "access_token" in resp_login_new.json()

        # 5. Login con la VIEJA contraseña → 401
        resp_login_old = client.post(
            "/auth/login",
            data={"username": user["email"], "password": user["password"]},
        )
        assert resp_login_old.status_code == 401

    def test_limite_token_reutilizado_retorna_400(
        self, client, seed_user, capture_reset_email
    ):
        """Reusar el MISMO token tras un reset exitoso → 400 (un solo uso)."""
        user = seed_user()

        client.post("/auth/forgot-password", json={"email": user["email"]})
        from conftest import extract_token_from_link
        token = extract_token_from_link(capture_reset_email[0]["link"])

        # Primer uso → éxito
        resp1 = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "NuevaP@ss1"},
        )
        assert resp1.status_code == 200

        # Segundo uso → 400
        resp2 = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "OtraP@ss2"},
        )
        assert resp2.status_code == 400

    def test_limite_password_exactamente_8_caracteres_retorna_200(
        self, client, seed_user, capture_reset_email
    ):
        """Nueva contraseña de exactamente 8 caracteres (mínimo) → 200."""
        user = seed_user()
        client.post("/auth/forgot-password", json={"email": user["email"]})
        from conftest import extract_token_from_link
        token = extract_token_from_link(capture_reset_email[0]["link"])

        resp = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "Abcd1234"},
        )
        assert resp.status_code == 200

    def test_limite_token_expirado_retorna_400(
        self, client, seed_user
    ):
        """Token de reset expirado → 400.

        Estrategia: fabricamos un JWT con exp en el pasado y lo insertamos
        en password_resets con su hash. verify_password_reset_token()
        decodifica el JWT, ve que la firma es correcta (usa SECRET_KEY real)
        pero el exp está en el pasado → jose.JWTError (exp claim) →
        devuelve None → endpoint responde 400.

        Nota: No podemos usar create_password_reset_token() porque siempre
        pone +30 min y no acepta expires_delta. Tampoco necesitamos pasar
        por el flujo forgot-password: fabricamos el token directamente.
        """
        user = seed_user()

        # JWT expirado: exp hace 1 hora
        expired_token = jwt.encode(
            {
                "sub": str(user["id"]),
                "exp": datetime.now(timezone.utc) - timedelta(hours=1),
                "purpose": "reset",
            },
            SECRET_KEY,
            algorithm=ALGORITHM,
        )

        # Lo insertamos en password_resets con su hash para que pase
        # la primera búsqueda en BD (hash match) pero falle en
        # verify_password_reset_token (JWT expirado).
        from app.auth.service import create_password_reset

        create_password_reset(
            user_id=user["id"],
            token=expired_token,
            exp=(datetime.now(timezone.utc) - timedelta(hours=1)).timestamp(),
        )

        resp = client.post(
            "/auth/reset-password",
            json={"token": expired_token, "new_password": "NuevaP@ss1"},
        )
        assert resp.status_code == 400

    def test_fallo_token_basura_retorna_400(self, client):
        """Token basura 'tokenbasura' → 400."""
        resp = client.post(
            "/auth/reset-password",
            json={"token": "tokenbasura", "new_password": "NuevaP@ss1"},
        )
        assert resp.status_code == 400

    def test_fallo_token_vacio_retorna_400(self, client):
        """Token vacío → 400."""
        resp = client.post(
            "/auth/reset-password",
            json={"token": "", "new_password": "NuevaP@ss1"},
        )
        assert resp.status_code == 400

    def test_fallo_password_7_caracteres_retorna_422(self, client):
        """Nueva contraseña de 7 caracteres (por debajo del mínimo) → 422."""
        resp = client.post(
            "/auth/reset-password",
            json={"token": "x", "new_password": "1234567"},
        )
        assert resp.status_code == 422