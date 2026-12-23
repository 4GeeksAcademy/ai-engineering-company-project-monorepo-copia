"""Inventory router — Hito 5 endpoints for medical supply management.

Provides 6 endpoints under /inventory for CRUD operations on
MedicalSupply, SupplyDelivery, and SupplyConsumption, including
computed current_stock and strict stock validation before outbound
movements.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.auth.users import ensure_user_uuid
from app.core.database import get_db
from app.core.security import get_current_user
from app.models import MedicalSupply, SupplyConsumption, SupplyDelivery
from app.schemas import (
    MedicalSupplyCreate,
    MedicalSupplyRead,
    OrderRead,
    SupplyConsumptionCreate,
    SupplyConsumptionRead,
    SupplyDeliveryCreate,
    SupplyDeliveryRead,
)

router = APIRouter(prefix="/inventory", tags=["inventory"])


# ── Helpers ──────────────────────────────────────────────────────────────


def _compute_stock(supply_id: int, db: Session) -> int:
    """Return current_stock = total_delivered - total_consumed for a supply."""
    total_delivered = db.execute(
        select(func.coalesce(func.sum(SupplyDelivery.quantity), 0)).where(
            SupplyDelivery.supply_id == supply_id
        )
    ).scalar()

    total_consumed = db.execute(
        select(func.coalesce(func.sum(SupplyConsumption.quantity), 0)).where(
            SupplyConsumption.supply_id == supply_id
        )
    ).scalar()

    return int(total_delivered) - int(total_consumed)


def _supply_to_read(supply: MedicalSupply, db: Session) -> MedicalSupplyRead:
    """Build a MedicalSupplyRead with computed current_stock."""
    return MedicalSupplyRead(
        id=supply.id,
        name=supply.name,
        sku=supply.sku,
        category=supply.category,
        unit=supply.unit,
        country=supply.country,
        current_stock=_compute_stock(supply.id, db),
    )


def _get_user_uuid(current_user: dict) -> str:
    """Return the persisted UUID for the authenticated TinyDB user."""
    return current_user.get("uuid") or ensure_user_uuid(current_user["id"])


# ── GET /inventory/products ──────────────────────────────────────────────


@router.get("/products", response_model=list[MedicalSupplyRead])
def list_products(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """List all medical supplies with their computed current_stock."""
    supplies = db.execute(select(MedicalSupply)).scalars().all()
    return [_supply_to_read(s, db) for s in supplies]


# ── POST /inventory/products ─────────────────────────────────────────────


@router.post("/products", response_model=MedicalSupplyRead, status_code=201)
def create_product(
    body: MedicalSupplyCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Create a new medical supply.

    Returns 409 if the SKU already exists.
    """
    existing = db.execute(
        select(MedicalSupply).where(MedicalSupply.sku == body.sku)
    ).scalar_one_or_none()

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A supply with SKU '{body.sku}' already exists.",
        )

    supply = MedicalSupply(**body.model_dump())
    db.add(supply)
    db.commit()
    db.refresh(supply)

    return MedicalSupplyRead(
        id=supply.id,
        name=supply.name,
        sku=supply.sku,
        category=supply.category,
        unit=supply.unit,
        country=supply.country,
        current_stock=0,
    )


# ── GET /inventory/products/{id} ──────────────────────────────────────────


@router.get("/products/{supply_id}", response_model=MedicalSupplyRead)
def get_product(
    supply_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Get a single medical supply with its computed current_stock."""
    supply = db.execute(
        select(MedicalSupply).where(MedicalSupply.id == supply_id)
    ).scalar_one_or_none()

    if supply is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supply with id {supply_id} not found.",
        )

    return _supply_to_read(supply, db)


# ── POST /inventory/orders/inbound ────────────────────────────────────────


@router.post("/orders/inbound", response_model=SupplyDeliveryRead, status_code=201)
def create_inbound_order(
    body: SupplyDeliveryCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Record a supply delivery (inbound order).

    Validates that the referenced supply exists.
    The user_uuid is extracted from the JWT token, not from the request body.
    """
    # Verify supply exists
    supply = db.execute(
        select(MedicalSupply).where(MedicalSupply.id == body.supply_id)
    ).scalar_one_or_none()

    if supply is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supply with id {body.supply_id} not found.",
        )

    delivery = SupplyDelivery(
        supply_id=body.supply_id,
        quantity=body.quantity,
        vendor_name=body.vendor_name,
        clinic_id=body.clinic_id,
        user_uuid=_get_user_uuid(current_user),
    )
    db.add(delivery)
    db.commit()
    db.refresh(delivery)

    return SupplyDeliveryRead(
        id=delivery.id,
        supply_id=delivery.supply_id,
        quantity=delivery.quantity,
        vendor_name=delivery.vendor_name,
        clinic_id=delivery.clinic_id,
        created_at=delivery.created_at,
        user_uuid=delivery.user_uuid,
    )


# ── POST /inventory/orders/outbound ───────────────────────────────────────


@router.post("/orders/outbound", response_model=SupplyConsumptionRead, status_code=201)
def create_outbound_order(
    body: SupplyConsumptionCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Record a supply consumption or waste (outbound order).

    Strictly validates stock BEFORE persisting — if the resulting
    stock would be negative the request is rejected with HTTP 400
    and a descriptive message.  Nothing is written to the database.
    """
    # Verify supply exists and get its name
    supply = db.execute(
        select(MedicalSupply).where(MedicalSupply.id == body.supply_id)
    ).scalar_one_or_none()

    if supply is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supply with id {body.supply_id} not found.",
        )

    # --- Stock validation (before any write) ---
    available = _compute_stock(body.supply_id, db)
    if available - body.quantity < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient stock for supply '{supply.name}'. "
                f"Available: {available}, requested: {body.quantity}."
            ),
        )

    consumption = SupplyConsumption(
        supply_id=body.supply_id,
        quantity=body.quantity,
        consumption_type=body.consumption_type,
        clinic_id=body.clinic_id,
        user_uuid=_get_user_uuid(current_user),
    )
    db.add(consumption)
    db.commit()
    db.refresh(consumption)

    return SupplyConsumptionRead(
        id=consumption.id,
        supply_id=consumption.supply_id,
        quantity=consumption.quantity,
        consumption_type=consumption.consumption_type,
        clinic_id=consumption.clinic_id,
        created_at=consumption.created_at,
        user_uuid=consumption.user_uuid,
    )


# ── GET /inventory/orders ─────────────────────────────────────────────────


@router.get("/orders", response_model=list[OrderRead])
def list_orders(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """List all deliveries and consumptions unified as orders.

    Returns movements from both tables, enriched with supply name
    and SKU, sorted by created_at descending (most recent first).
    """
    # Fetch deliveries with their related supply
    deliveries = db.execute(
        select(SupplyDelivery)
        .options(selectinload(SupplyDelivery.supply))
        .order_by(SupplyDelivery.created_at.desc())
    ).scalars().all()

    # Fetch consumptions with their related supply
    consumptions = db.execute(
        select(SupplyConsumption)
        .options(selectinload(SupplyConsumption.supply))
        .order_by(SupplyConsumption.created_at.desc())
    ).scalars().all()

    # Build OrderRead list
    orders: list[OrderRead] = []

    for d in deliveries:
        orders.append(
            OrderRead(
                movement_type="delivery",
                movement_id=d.id,
                supply_id=d.supply_id,
                quantity=d.quantity,
                clinic_id=d.clinic_id,
                created_at=d.created_at,
                user_uuid=d.user_uuid,
                vendor_name=d.vendor_name,
                consumption_type="",
                supply_name=d.supply.name if d.supply else "",
                supply_sku=d.supply.sku if d.supply else "",
            )
        )

    for c in consumptions:
        orders.append(
            OrderRead(
                movement_type="consumption",
                movement_id=c.id,
                supply_id=c.supply_id,
                quantity=c.quantity,
                clinic_id=c.clinic_id,
                created_at=c.created_at,
                user_uuid=c.user_uuid,
                vendor_name="",
                consumption_type=c.consumption_type,
                supply_name=c.supply.name if c.supply else "",
                supply_sku=c.supply.sku if c.supply else "",
            )
        )

    # Sort by created_at descending (most recent first)
    orders.sort(key=lambda o: o.created_at, reverse=True)

    return orders
