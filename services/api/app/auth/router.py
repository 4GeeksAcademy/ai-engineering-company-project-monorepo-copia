import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field

from app.core.config import FRONTEND_URL
from app.core.email_service import send_reset_email
from app.auth.schemas import AuthMeResponse, UserUpdate
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    get_current_user,
    verify_password,
    verify_password_reset_token,
)
from app.auth.service import create_password_reset, get_password_reset, mark_password_reset_used
from app.auth.profiles import get_profile_by_user_id
from app.auth.users import get_user_by_email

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


class PasswordChangedResponse(BaseModel):
    message: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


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
    token = create_access_token(user["id"])
    return TokenResponse(access_token=token)


@router.get("/me", response_model=AuthMeResponse)
def get_me(current_user: dict = Depends(get_current_user)):
    profile = get_profile_by_user_id(current_user["id"])
    return AuthMeResponse(
        email=current_user["email"],
        role=current_user.get("role", "user"),
        profile=profile,
    )


@router.post("/forgot-password", response_model=ForgotPasswordResponse, status_code=status.HTTP_200_OK)
def forgot_password(body: ForgotPasswordRequest) -> ForgotPasswordResponse:
    """Solicita un enlace de reseteo de contraseña. Siempre responde 200 por seguridad."""
    from app.auth.users import get_user_by_email

    user = get_user_by_email(str(body.email))
    if user is not None:
        from app.auth.schemas import UserUpdate
        from app.auth.users import update_user

        user_id = user["id"]
        token = create_password_reset_token(user_id)
        exp = (datetime.now(timezone.utc) + timedelta(minutes=30)).timestamp()
        create_password_reset(user_id, token, exp)
        reset_link = f"{FRONTEND_URL}/auth/reset-password?token={token}"
        send_reset_email(str(body.email), reset_link)
    return ForgotPasswordResponse()


@router.post("/reset-password", response_model=PasswordChangedResponse, status_code=status.HTTP_200_OK)
def reset_password(body: ResetPasswordRequest) -> dict:
    """Cambia la contraseña con un token de un solo uso recibido por email."""
    user_id = verify_password_reset_token(body.token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Token inválido o expirado")

    record = get_password_reset(body.token)
    if record is None or record.get("used"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Token inválido o expirado")

    from app.auth.schemas import UserUpdate
    from app.auth.users import update_user

    update_user(user_id, UserUpdate(password=body.new_password))
    mark_password_reset_used(record["id"])
    return {"message": "Contraseña actualizada correctamente"}


@router.post("/change-password", response_model=PasswordChangedResponse, status_code=status.HTTP_200_OK)
def change_password(body: ChangePasswordRequest, current_user: dict = Depends(get_current_user)) -> dict:
    """Cambia la contraseña estando autenticado. Requiere la contraseña actual."""
    if not verify_password(body.current_password, current_user["hashed_password"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="La contraseña actual no es correcta")

    from app.auth.schemas import UserUpdate
    from app.auth.users import update_user

    update_user(current_user["id"], UserUpdate(password=body.new_password))
    return {"message": "Contraseña actualizada correctamente"}


# Necesario para evitar NameError por el uso diferido de timedelta
from datetime import timedelta  # noqa: E402
