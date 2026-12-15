"""Tests para POST /auth/forgot-password.

Verifica que el endpoint siempre responda 200 (por seguridad, no enumeración),
pero que solo cree registro en password_resets y capture email cuando el
usuario exista.
"""

import pytest
from tinydb import Query, TinyDB

ResetQuery = Query()


class TestForgotPassword:
    """POST /auth/forgot-password — Solicitar reseteo de contraseña."""

    def test_feliz_email_existente_crea_registro_y_captura_email(
        self, client, seed_user, capture_reset_email
    ):
        """Email existente → 200; se crea registro en password_resets con
        used=False y exp en el futuro; el captor recibió 1 email con link.
        """
        user = seed_user()
        response = client.post(
            "/auth/forgot-password", json={"email": user["email"]}
        )
        assert response.status_code == 200
        assert response.json()["message"] == "Si el email existe, recibirás un enlace de recuperación"

        # Verificar que se creó un registro en password_resets
        db = TinyDB("db.json")
        records = db.table("password_resets").all()
        db.close()
        assert len(records) == 1
        rec = records[0]
        assert rec["used"] is False
        assert rec["exp"] > 0  # timestamp de expiración presente

        # Verificar que el captor recibió exactamente 1 email con un link
        assert len(capture_reset_email) == 1
        assert capture_reset_email[0]["to"] == user["email"]
        assert "token=" in capture_reset_email[0]["link"]

    def test_limite_email_en_mayusculas_tambien_crea_registro_y_email(
        self, client, seed_user, capture_reset_email
    ):
        """Email en MAYÚSCULAS → también encuentra al usuario, crea registro y email.

        Regresión del bug #2 que acabamos de arreglar: el email se normaliza
        con strip().lower() antes de buscar en la BD.
        """
        user = seed_user()  # email: "testuser@healthcore.com"
        email_mayus = user["email"].upper()

        response = client.post(
            "/auth/forgot-password", json={"email": email_mayus}
        )
        assert response.status_code == 200

        # Verificar registro creado
        db = TinyDB("db.json")
        records = db.table("password_resets").all()
        db.close()
        assert len(records) == 1

        # Verificar email capturado
        assert len(capture_reset_email) == 1
        assert "token=" in capture_reset_email[0]["link"]

    def test_limite_email_inexistente_200_sin_registro_sin_email(
        self, client, capture_reset_email
    ):
        """Email inexistente → 200 con el MISMO body pero SIN registro ni email.

        Por seguridad el mensaje es idéntico para no permitir enumeración
        de usuarios.
        """
        response = client.post(
            "/auth/forgot-password", json={"email": "nobody@nowhere.com"}
        )
        assert response.status_code == 200
        assert response.json()["message"] == "Si el email existe, recibirás un enlace de recuperación"

        # No debe haber registros en password_resets
        db = TinyDB("db.json")
        records = db.table("password_resets").all()
        db.close()
        assert len(records) == 0

        # No debe haber emails capturados
        assert len(capture_reset_email) == 0

    def test_fallo_email_invalido_retorna_422(self, client):
        """Email sin formato válido → 422."""
        response = client.post(
            "/auth/forgot-password", json={"email": "esto-no-es-un-email"}
        )
        assert response.status_code == 422