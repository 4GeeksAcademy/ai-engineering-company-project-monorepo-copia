from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.schemas import ProfileMeResponse, ProfileUpdate
from app.core.security import get_current_user
from app.auth import profiles as profile_service

router = APIRouter(prefix="/profiles", tags=["Profiles"])


@router.get("/me", response_model=ProfileMeResponse)
def get_my_profile(current_user: dict[str, Any] = Depends(get_current_user)):
    profile = profile_service.get_profile_by_user_id(current_user["id"])
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Perfil no encontrado")
    return profile


@router.put("/me", response_model=ProfileMeResponse)
def update_my_profile(updates: ProfileUpdate, current_user: dict[str, Any] = Depends(get_current_user)):
    try:
        return profile_service.update_profile(current_user["id"], updates)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
