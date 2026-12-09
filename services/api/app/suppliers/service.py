from typing import Any, Optional

from app.core.database import suppliers_table


def create_supplier(data: dict[str, Any]) -> dict[str, Any]:
    doc_id = suppliers_table.insert(data)
    data["id"] = doc_id
    return data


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


def get_supplier(supplier_id: int) -> Optional[dict[str, Any]]:
    doc = suppliers_table.get(doc_id=supplier_id)
    if doc is None:
        return None
    result = dict(doc)
    result["id"] = supplier_id
    return result


def update_supplier(supplier_id: int, data: dict[str, Any]) -> Optional[dict[str, Any]]:
    suppliers_table.update(data, doc_ids=[supplier_id])
    return get_supplier(supplier_id)


def delete_supplier(supplier_id: int) -> bool:
    old = suppliers_table.get(doc_id=supplier_id)
    if old is None:
        return False
    suppliers_table.remove(doc_ids=[supplier_id])
    return True
