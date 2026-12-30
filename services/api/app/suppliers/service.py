from typing import Any, Optional

from app.core.database import suppliers_table
from app.core.cache import cached, invalidate_keys


SUPPLIERS_LIST_PREFIX = "suppliers.list"
SUPPLIERS_GET_PREFIX = "suppliers.get"


@cached(ttl=30)
def list_suppliers(
    country: Optional[str] = None,
    category: Optional[str] = None,
) -> list[dict[str, Any]]:
    result = []
    for document in suppliers_table:
        doc = dict(document)
        if country and doc.get("country") != country:
            continue
        if category and category not in doc.get("categories", []):
            continue
        doc["id"] = document.doc_id
        result.append(doc)
    return result


@cached(ttl=30)
def get_supplier(supplier_id: int) -> Optional[dict[str, Any]]:
    doc = suppliers_table.get(doc_id=supplier_id)
    if doc is None:
        return None
    result = dict(doc)
    result["id"] = supplier_id
    return result


def create_supplier(data: dict[str, Any]) -> dict[str, Any]:
    doc_id = suppliers_table.insert(data)
    data["id"] = doc_id
    # Invalidar listas cacheadas (los nuevos proveedores afectan listados)
    invalidate_keys(SUPPLIERS_LIST_PREFIX)
    return data


def update_supplier(supplier_id: int, data: dict[str, Any]) -> Optional[dict[str, Any]]:
    suppliers_table.update(data, doc_ids=[supplier_id])
    # Invalidar tanto listas como el supplier individual
    invalidate_keys(SUPPLIERS_LIST_PREFIX)
    invalidate_keys(SUPPLIERS_GET_PREFIX)
    return get_supplier(supplier_id)


def delete_supplier(supplier_id: int) -> bool:
    old = suppliers_table.get(doc_id=supplier_id)
    if old is None:
        return False
    suppliers_table.remove(doc_ids=[supplier_id])
    # Invalidar listas y el supplier individual
    invalidate_keys(SUPPLIERS_LIST_PREFIX)
    invalidate_keys(SUPPLIERS_GET_PREFIX)
    return True
