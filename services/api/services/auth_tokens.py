import hashlib
from typing import Any, Optional

from tinydb import Query

from database import password_resets_table

ResetQuery = Query()


def _hash_token(token: str) -> str:
    """Hashea un token con SHA-256 para almacenarlo de forma segura en la BD."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_password_reset(user_id: int, token: str, exp: float) -> dict[str, Any]:
    """Crea un registro de token de reseteo de contraseña.

    El token se guarda hasheado (SHA-256). El token en plano solo viaja
    por URL/email y nunca se persiste.
    """
    record = {
        "user_id": user_id,
        "token": _hash_token(token),
        "exp": exp,
        "used": False,
    }
    doc_id = password_resets_table.insert(record)
    record["id"] = doc_id
    return record


def get_password_reset(token: str) -> Optional[dict[str, Any]]:
    """Obtiene un registro de token de reseteo por su token (plano).

    Hashea el token internamente ANTES de buscar en la BD.
    """
    hashed = _hash_token(token)
    record = password_resets_table.get(ResetQuery.token == hashed)
    if record is None:
        return None
    result = dict(record)
    result["id"] = record.doc_id
    return result


def mark_password_reset_used(token: str) -> Optional[dict[str, Any]]:
    """Marca un token de reseteo como usado. Recibe el token plano, lo hashea internamente."""
    hashed = _hash_token(token)
    record = password_resets_table.get(ResetQuery.token == hashed)
    if record is None:
        return None
    password_resets_table.update({"used": True}, doc_ids=[record.doc_id])
    updated = dict(record)
    updated["used"] = True
    updated["id"] = record.doc_id
    return updated
