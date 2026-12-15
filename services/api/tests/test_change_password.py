"""Tests para POST /auth/change-password.

Verifica que un usuario autenticado pueda cambiar su contraseña
y que los casos límite (contraseña incorrecta, corta, sin token)
se manejen correctamente.
"""

import pytest


class TestChangePassword:
    """POST /auth/change-password — Cambiar contraseña estando autenticado."""

    def test_feliz_password_correcta_login_con_nueva_funciona(
        self, client, seed_user, auth_headers
    ):
        """Contraseña actual correcta → 200; luego login con la NUEVA
        funciona y con la actual (vieja) da 401.
        """
        user = seed_user()
        headers = auth_headers(user=user)
        nueva_password = "NuevaP@ss1"

        resp = client.post(
            "/auth/change-password",
            json={"current_password": user["password"], "new_password": nueva_password},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["message"] == "Contraseña actualizada correctamente"

        # Login con la NUEVA contraseña → 200
        resp_login_new = client.post(
            "/auth/login",
            data={"username": user["email"], "password": nueva_password},
        )
        assert resp_login_new.status_code == 200
        assert "access_token" in resp_login_new.json()

        # Login con la VIEJA contraseña → 401
        resp_login_old = client.post(
            "/auth/login",
            data={"username": user["email"], "password": user["password"]},
        )
        assert resp_login_old.status_code == 401

    def test_limite_password_exactamente_8_caracteres_retorna_200(
        self, client, seed_user, auth_headers
    ):
        """Nueva contraseña de exactamente 8 caracteres (mínimo) → 200."""
        user = seed_user()
        headers = auth_headers(user=user)
        resp = client.post(
            "/auth/change-password",
            json={"current_password": user["password"], "new_password": "Abcd1234"},
            headers=headers,
        )
        assert resp.status_code == 200

    def test_limite_misma_password_actual_como_nueva_retorna_200(
        self, client, seed_user, auth_headers
    ):
        """Misma contraseña actual como nueva → 200.

        Observación: hoy el endpoint lo permite (no hay validación
        de que la nueva sea diferente de la actual). No se modifica
        en este hito.
        """
        user = seed_user()
        headers = auth_headers(user=user)
        resp = client.post(
            "/auth/change-password",
            json={"current_password": user["password"], "new_password": user["password"]},
            headers=headers,
        )
        assert resp.status_code == 200

    def test_fallo_password_actual_incorrecta_retorna_400(
        self, client, seed_user, auth_headers
    ):
        """Contraseña actual incorrecta → 400."""
        user = seed_user()
        headers = auth_headers(user=user)
        resp = client.post(
            "/auth/change-password",
            json={"current_password": "WrongP@ss1", "new_password": "NuevaP@ss1"},
            headers=headers,
        )
        assert resp.status_code == 400

    def test_fallo_sin_token_retorna_401(self, client, seed_user):
        """Sin token (sin cabecera Authorization) → 401."""
        resp = client.post(
            "/auth/change-password",
            json={"current_password": "S3cur3P@ss!", "new_password": "NuevaP@ss1"},
        )
        assert resp.status_code == 401

    def test_fallo_password_7_caracteres_retorna_422(
        self, client, seed_user, auth_headers
    ):
        """Nueva contraseña de 7 caracteres (por debajo del mínimo) → 422."""
        user = seed_user()
        headers = auth_headers(user=user)
        resp = client.post(
            "/auth/change-password",
            json={"current_password": user["password"], "new_password": "1234567"},
            headers=headers,
        )
        assert resp.status_code == 422