"""Tests para GET /auth/me.

Verifica que el endpoint devuelva el perfil del usuario autenticado
y que se comporten correctamente los casos límite: perfil ausente,
usuario borrado, token inválido, etc.
"""

from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.core.config import ALGORITHM, SECRET_KEY


class TestGetMe:
    """GET /auth/me — Obtener perfil del usuario autenticado."""

    def test_feliz_token_valido_retorna_email_y_role(self, client, seed_user, auth_headers):
        """Token válido → 200 con email y role del usuario correctos."""
        user = seed_user()
        headers = auth_headers(user=user)
        response = client.get("/auth/me", headers=headers)

        assert response.status_code == 200
        data = response.json()
        assert data["email"] == user["email"]
        assert data["role"] == user["role"]

    def test_limite_usuario_sin_perfil_retorna_profile_null(self, client, seed_user, auth_headers):
        """Usuario al que se le borró el perfil de la BD → 200 con profile: null.

        La ausencia de perfil no rompe /me. Es diferente de GET /profiles/me
        que sí responde 404 si no existe el perfil.
        """
        user = seed_user()
        headers = auth_headers(user=user)

        # Borramos el perfil directamente de la BD
        from app.core.database import profiles_table
        from app.auth.profiles import get_profile_by_user_id

        profile = get_profile_by_user_id(user["id"])
        assert profile is not None  # seed_user crea perfil automáticamente
        profiles_table.remove(doc_ids=[profile["id"]])

        response = client.get("/auth/me", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == user["email"]
        assert data["profile"] is None

    def test_fallo_sin_token_retorna_401(self, client):
        """Sin cabecera Authorization → 401."""
        response = client.get("/auth/me")
        assert response.status_code == 401

    def test_fallo_usuario_borrado_de_bd_retorna_401(self, client, seed_user):
        """Token de un usuario BORRADO de la BD → 401.

        El token está firmado y es válido, pero el subject (user_id)
        ya no existe en users_table. get_current_user debe rechazarlo.
        """
        user = seed_user()
        # Conseguimos un token válido haciendo login
        login_resp = client.post(
            "/auth/login",
            data={"username": user["email"], "password": user["password"]},
        )
        assert login_resp.status_code == 200
        token = login_resp.json()["access_token"]

        # Borramos al usuario de la BD
        from app.core.database import users_table
        users_table.remove(doc_ids=[user["id"]])

        response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401

    def test_fallo_token_fabricado_con_otro_secreto_retorna_401(self, client):
        """Token fabricado con otra key → 401.

        jose intenta decodificar con SECRET_KEY real, falla porque
        el token está firmado con otro secreto.
        """
        fake_token = jwt.encode(
            {"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
            "otro-secreto-falso",
            algorithm=ALGORITHM,
        )
        response = client.get("/auth/me", headers={"Authorization": f"Bearer {fake_token}"})
        assert response.status_code == 401