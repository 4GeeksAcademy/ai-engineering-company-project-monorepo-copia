from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
from app.core.database import suppliers_table
from app.suppliers.schemas import SupplierCreate, SupplierResponse, SupplierSummary, RateUpdate, StatusUpdate
from app.core.security import get_current_user
from app.suppliers.service import create_supplier, list_suppliers, get_supplier, update_supplier, delete_supplier
from datetime import datetime

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.post("", response_model=SupplierResponse, status_code=201)
def create_supplier_endpoint(supplier: SupplierCreate, current_user: dict = Depends(get_current_user)):
    doc = supplier.model_dump()
    doc["updated_at"] = datetime.now().isoformat()
    return create_supplier(doc)


@router.get("", response_model=List[SupplierSummary])
def get_suppliers_endpoint(
    country: Optional[str] = None,
    category: Optional[str] = None,
    current_user: dict = Depends(get_current_user),
):
    return list_suppliers(country, category)


@router.get("/{supplier_id}", response_model=SupplierResponse)
def get_supplier_endpoint(supplier_id: int, current_user: dict = Depends(get_current_user)):
    result = get_supplier(supplier_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
    return result


@router.patch("/{supplier_id}/{field}", response_model=SupplierResponse)
def patch_supplier(supplier_id: int, field: str, body: RateUpdate | StatusUpdate, current_user: dict = Depends(get_current_user)):
    if field not in ("rate", "status"):
        raise HTTPException(
            status_code=400, detail="Campo no válido. Usa 'rate' o 'status'.")
    update_data: dict[str, object] = {"updated_at": datetime.now().isoformat()}
    if field == "rate":
        if not isinstance(body, RateUpdate):
            raise HTTPException(
                status_code=400, detail="Body debe contener monthly_rate")
        update_data["monthly_rate"] = body.monthly_rate
    else:
        if not isinstance(body, StatusUpdate):
            raise HTTPException(
                status_code=400, detail="Body debe contener status")
        update_data["status"] = body.status
    result = update_supplier(supplier_id, update_data)
    if result is None:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
    return result


@router.delete("/{supplier_id}", response_model=None, status_code=204)
def delete_supplier_endpoint(supplier_id: int, current_user: dict = Depends(get_current_user)):
    if not delete_supplier(supplier_id):
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
