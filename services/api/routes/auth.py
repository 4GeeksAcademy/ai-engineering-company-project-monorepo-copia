import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field

from config import FRONTEND_URL
from email_service import send_reset_email
from models_auth import AuthMeResponse, UserUpdate
from security import (
    create_access_token,
    create_password_reset_token,
    get_current_user,
    verify_password,
    verify_password_reset_token,
)
from services.auth_tokens import create_password_reset, get_password_reset, mark_password_reset_used
from services.profiles import get_profile_by_user_id
from services.users import get_user_by_email

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ── Schemas ────────────────────────────────────────────────────────────────


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str = "Si el email existe, recibirás un enlace de recuperación"


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ResetPasswordResponse(BaseModel):
    message: str = "Contraseña restablecida correctamente"


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordResponse(BaseModel):
    message: str = "Contraseña actualizada correctamente"


# ── Helpers ────────────────────────────────────────────────────────────────


def _send_reset_email(email: str, reset_link: str) -> None:
    """Envía el email de reseteo. Delega en email.send_reset_email().

    Si la API key no está configurada o la llamada falla, loguea el link
    en consola. NUNCA lanza excepción — forgot-password debe responder 200
    siempre.
    """
    if send_reset_email(email, reset_link):
        return

    # Si el envío falló (falta API key, error de red, respuesta no 200),
    # logueamos el link como fallback.
    logger.info(
        "⚠️  No se pudo enviar el email. Link directo:\n"
        "    Email: %s\n"
        "    Link : %s",
        email,
        reset_link,
    )


# ── Endpoints ──────────────────────────────────────────────────────────────


@router.post("/login", response_model=TokenResponse)
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    user = get_user_by_email(form_data.username)
    if user is None or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(access_token=create_access_token(user["id"]))


@router.get("/me", response_model=AuthMeResponse)
def get_me(current_user: dict = Depends(get_current_user)):
    profile = get_profile_by_user_id(current_user["id"])
    return {
        "email": current_user["email"],
        "role": current_user["role"],
        "profile": profile,
    }


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(body: ForgotPasswordRequest):
    """Solicitud de reseteo de contraseña.

    SIEMPRE responde 200 con el mismo mensaje, exista o no el email.
    Si RESEND_API_KEY no está configurada, loguea el link en consola.
    """
    user = get_user_by_email(body.email)

    if user is not None:
        jwt_token = create_password_reset_token(user["id"])
        exp_timestamp = datetime.now(timezone.utc).timestamp() + 3600  # 1 hora
        create_password_reset(user["id"], jwt_token, exp_timestamp)
        reset_link = f"{FRONTEND_URL}/auth/reset-password?token={jwt_token}"
        _send_reset_email(body.email, reset_link)
    else:
        # El email no existe — solo logueamos para debug, la respuesta es idéntica
        logger.info("Email no registrado solicitó reset: %s", body.email)

    return ForgotPasswordResponse()


@router.post("/reset-password", response_model=ResetPasswordResponse)
def reset_password(body: ResetPasswordRequest):
    """Restablece la contraseña usando un token JWT de reseteo.

    Devuelve 400 con mensaje genérico en TODOS los casos de error:
    - Token inválido (formato JWT incorrecto)
    - Token expirado
    - Token ya usado
    - Token no encontrado en BD
    """
    # 1. Verificar que el JWT es válido y tiene purpose="reset"
    user_id = verify_password_reset_token(body.token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enlace inválido o expirado",
        )

    # 2. Buscar el token hasheado en la BD
    record = get_password_reset(body.token)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enlace inválido o expirado",
        )

    # 3. Verificar que no esté usado
    if record.get("used", False):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enlace inválido o expirado",
        )

    # 4. Actualizar la contraseña en la BD
    update_data = UserUpdate(password=body.new_password)
    from services.users import update_user
    update_user(user_id, update_data)

    # 5. Marcar el token como usado (no se borra, para evitar reuso)
    mark_password_reset_used(body.token)

    return ResetPasswordResponse()


@router.post("/change-password", response_model=ChangePasswordResponse)
def change_password(body: ChangePasswordRequest, current_user: dict = Depends(get_current_user)):
    """Cambia la contraseña del usuario autenticado.

    Requiere la contraseña actual para verificar identidad.
    """
    # Verificar contraseña actual
    if not verify_password(body.current_password, current_user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual no es correcta",
        )

    # Actualizar a la nueva contraseña
    update_data = UserUpdate(password=body.new_password)
    from services.users import update_user
    update_user(current_user["id"], update_data)

    return ChangePasswordResponse()
