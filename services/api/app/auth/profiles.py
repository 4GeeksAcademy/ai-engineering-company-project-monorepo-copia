from datetime import datetime, timezone
from typing import Any, Optional

from tinydb import Query

from app.core.database import profiles_table
from app.auth.schemas import ProfileCreate, ProfileUpdate

ProfileQuery = Query()


def create_profile(profile_data: ProfileCreate) -> dict[str, Any]:
    data = profile_data.model_dump()
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    profile_id = profiles_table.insert(data)
    data["id"] = profile_id
    return data


def get_profile_by_id(profile_id: int) -> Optional[dict[str, Any]]:
    profile = profiles_table.get(doc_id=profile_id)
    if profile is None:
        return None
    result = dict(profile)
    result["id"] = profile_id
    return result


def get_profile_by_user_id(user_id: int) -> Optional[dict[str, Any]]:
    profile = profiles_table.get(ProfileQuery.user_id == user_id)
    if profile is None:
        return None
    result = dict(profile)
    result["id"] = profile.doc_id
    return result


def update_profile(user_id: int, updates: ProfileUpdate) -> dict[str, Any]:
    profile = profiles_table.get(ProfileQuery.user_id == user_id)
    if profile is None:
        raise ValueError("Perfil no encontrado")
    data = updates.model_dump(exclude_unset=True)
    if data:
        data["updated_at"] = datetime.now(timezone.utc).isoformat()
        profiles_table.update(data, doc_ids=[profile.doc_id])
    profile = profiles_table.get(ProfileQuery.user_id == user_id)
    result = dict(profile)
    result["id"] = profile.doc_id
    return result
