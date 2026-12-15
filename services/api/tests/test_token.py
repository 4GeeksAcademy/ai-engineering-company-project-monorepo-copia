"""Tests unitarios de app/core/security.py — sin HTTP.

Verifican la creación, decodificación y validación de tokens JWT,
el hash de contraseñas y los casos límite de expiración y firma.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from jose import JWTError, ExpiredSignatureError, jwt

from app.core.config import ALGORITHM, SECRET_KEY
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    hash_password,
    verify_password,
    verify_password_reset_token,
)


# ── Camino feliz ──────────────────────────────────────────────────────────


class TestAccessTokenHappyPath:
    """Tokens de acceso: creación y decodificación básica."""

    def test_access_token_contiene_sub_y_expiracion_futura(self):
        """create_access_token(id) → el payload decodificado contiene
        sub=str(id) y exp > ahora."""
        user_id = 42
        token = create_access_token(user_id)
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        assert payload["sub"] == str(user_id)
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        assert exp > datetime.now(timezone.utc)


class TestPasswordHashRoundtrip:
    """Hash y verificación de contraseñas con bcrypt."""

    def test_hash_y_verify_password_hacen_roundtrip(self):
        """hash_password("x") → verify_password("x", hash) es True."""
        plain = "S3cur3P@ss!"
        hashed = hash_password(plain)
        assert verify_password(plain, hashed) is True


# ── Límite ────────────────────────────────────────────────────────────────


class TestTokenValidity:
    """Fronteras temporales y de integridad de tokens."""

    def test_token_recien_creado_es_valido(self):
        """Un token recién creado se decodifica sin lanzar excepción."""
        token = create_access_token(1)
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        assert payload["sub"] == "1"

    def test_token_expirado_un_segundo_es_rechazado(self):
        """create_access_token con expires_delta=-1 segundo → decode lanza
        ExpiredSignatureError."""
        token = create_access_token(1, expires_delta=timedelta(seconds=-1))
        with pytest.raises(ExpiredSignatureError):
            jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

    def test_token_con_un_minuto_mas_sigue_valido(self):
        """create_access_token con expires_delta=1 minuto → decodifica
        sin error."""
        token = create_access_token(1, expires_delta=timedelta(minutes=1))
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        assert payload["sub"] == "1"


# ── Modo de fallo ─────────────────────────────────────────────────────────


class TestTokenFailureModes:
    """Tokens malformados, firma alterada, propósitos incorrectos."""

    def test_token_con_firma_alterada_es_rechazado(self):
        """Token firmado con otra clave → jwt.decode con SECRET_KEY real
        lanza JWTError."""
        otro_secreto = "otro-secreto-falso"
        token = jwt.encode({"sub": "1"}, otro_secreto, algorithm=ALGORITHM)
        with pytest.raises(JWTError):
            jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

    def test_token_basura_es_rechazado(self):
        """Una cadena que no es un JWT → jwt.decode lanza JWTError."""
        with pytest.raises(JWTError):
            jwt.decode("no-es-un-jwt", SECRET_KEY, algorithms=[ALGORITHM])

    def test_token_de_acceso_no_sirve_como_reset(self):
        """create_access_token no tiene purpose='reset' →
        verify_password_reset_token devuelve None."""
        token = create_access_token(1)
        assert verify_password_reset_token(token) is None

    def test_token_reset_expirado_devuelve_none(self):
        """JWT con purpose='reset' y exp en el pasado →
        verify_password_reset_token devuelve None."""
        past = datetime.now(timezone.utc) - timedelta(hours=1)
        payload = {
            "sub": "1",
            "exp": past,
            "purpose": "reset",
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        assert verify_password_reset_token(token) is None

    def test_token_reset_con_sub_no_numerico_devuelve_none(self):
        """JWT con purpose='reset' y sub='abc' →
        verify_password_reset_token devuelve None."""
        future = datetime.now(timezone.utc) + timedelta(hours=1)
        payload = {
            "sub": "abc",
            "exp": future,
            "purpose": "reset",
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        assert verify_password_reset_token(token) is None


class TestPasswordFailureModes:
    """Contraseñas con hash inválido o corrupto."""

    def test_verify_password_con_hash_corrupto_devuelve_false(self):
        """verify_password con un hash que no es bcrypt → False,
        sin lanzar excepción."""
        assert verify_password("x", "hash-corrupto-no-bcrypt") is False


class TestJWTNonNumericSub:
    """JWT con sub no numérico."""

    def test_get_current_user_con_sub_no_numerico_lanza_401(self):
        """get_current_user con JWT firmado y sub='abc' (no numérico)
        → HTTPException 401. Cubre security.py:70.
        """
        import asyncio
        from jose import jwt
        from app.core.config import ALGORITHM, SECRET_KEY
        from app.core.security import get_current_user

        token = jwt.encode({"sub": "abc"}, SECRET_KEY, algorithm=ALGORITHM)
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(get_current_user(token=token))
        assert exc_info.value.status_code == 401
