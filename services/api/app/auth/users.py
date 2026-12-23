from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from fastapi import HTTPException, status
from tinydb import Query

from app.core.database import profiles_table, users_table
from app.auth.schemas import UserCreate, UserRole, UserUpdate
from app.core.security import hash_password

UserQuery = Query()


def create_user(user_data: UserCreate) -> dict[str, Any]:
    email = str(user_data.email).strip().lower()
    if get_user_by_email(email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="El email ya está registrado")

    profile_data = {
        "name": user_data.name or user_data.full_name,
        "phone": user_data.phone,
        "address": user_data.address,
    }
    data = user_data.model_dump(
        exclude={"password", "name", "phone", "address"})
    data["email"] = email
    data["role"] = UserRole.user.value
    data["hashed_password"] = hash_password(user_data.password)
    data["created_at"] = datetime.now(timezone.utc).isoformat()
    data["uuid"] = str(uuid4())
    user_id = users_table.insert(data)
    data["id"] = user_id

    # Crear perfil asociado
    from app.auth.schemas import ProfileCreate
    from app.auth.profiles import create_profile

    create_profile(ProfileCreate(**profile_data, user_id=user_id))

    return data


def list_users() -> list[dict[str, Any]]:
    result = []
    for document in users_table:
        doc = dict(document)
        doc["id"] = document.doc_id
        result.append(doc)
    return result


def get_user_by_id(user_id: int) -> Optional[dict[str, Any]]:
    user = users_table.get(doc_id=user_id)
    if user is None:
        return None
    result = dict(user)
    result["id"] = user_id
    return result


def ensure_user_uuid(user_id: int) -> str:
    user = users_table.get(doc_id=user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    user_uuid = user.get("uuid")
    if not user_uuid:
        user_uuid = str(uuid4())
        users_table.update({"uuid": user_uuid}, doc_ids=[user_id])
    return user_uuid


def get_user_by_email(email: str) -> Optional[dict[str, Any]]:
    user = users_table.get(UserQuery.email == email)
    if user is None:
        return None
    result = dict(user)
    result["id"] = user.doc_id
    return result


def update_user(user_id: int, updates: UserUpdate) -> dict[str, Any]:
    data = updates.model_dump(exclude_unset=True)
    if "password" in data:
        data["hashed_password"] = hash_password(data.pop("password"))
    if data:
        data.pop("password", None)
        users_table.update(data, doc_ids=[user_id])
        if "role" in data or "email" in data or "full_name" in data:
            pass  # campos actualizados
    user = users_table.get(doc_id=user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    result = dict(user)
    result["id"] = user_id
    return result
