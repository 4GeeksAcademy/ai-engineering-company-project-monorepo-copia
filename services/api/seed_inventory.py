"""Seed script for Hito 5 — Inventory demo data.

Creates 6 MedicalSupply records, >=4 SupplyDeliveries and >=3
SupplyConsumptions with exact quantities so that the final net stock
matches the specification:

    HCR-PPE-001  ->  60
    HCR-PPE-002  ->  30
    HCR-WND-001  ->  20
    HCR-DIAG-001  ->  60
    HCR-DIAG-002  ->   0
    HCR-MED-001  ->  20

Idempotent: if the SKUs already exist the script prints a message and
exits without duplicating data.

Usage:
    uv run python seed_inventory.py
"""

from datetime import datetime, timezone

from sqlmodel import select

from sqlmodel import SQLModel

from app.auth.users import ensure_user_uuid
from app.auth.schemas import UserCreate
from app.auth.users import create_user, get_user_by_email
from app.core.database import engine, get_db
from app.models import MedicalSupply, SupplyConsumption, SupplyDelivery

# ── Seed data ────────────────────────────────────────────────────────────

SUPPLIES = [
    MedicalSupply(
        name="Guantes de nitrilo (caja de 100)",
        sku="HCR-PPE-001",
        category="ppe",
        unit="box",
        country="US",
    ),
    MedicalSupply(
        name="Mascarilla quirúrgica (pack de 50)",
        sku="HCR-PPE-002",
        category="ppe",
        unit="pack",
        country="UK",
    ),
    MedicalSupply(
        name="Apósito adhesivo para heridas",
        sku="HCR-WND-001",
        category="wound_care",
        unit="box",
        country="US",
    ),
    MedicalSupply(
        name="Test rápido de estreptococo",
        sku="HCR-DIAG-001",
        category="diagnostics",
        unit="unit",
        country="US",
    ),
    MedicalSupply(
        name="Tiras reactivas glucemia (50)",
        sku="HCR-DIAG-002",
        category="diagnostics",
        unit="box",
        country="UK",
    ),
    MedicalSupply(
        name="Solución salina 0,9% 500ml",
        sku="HCR-MED-001",
        category="medications",
        unit="vial",
        country="US",
    ),
]

# (supply_sku, quantity, vendor_name, clinic_id)
DELIVERIES = [
    ("HCR-PPE-001", 80, "MedLine Industries", 1),
    ("HCR-PPE-001", 40, "Cardinal Health UK", 10),
    ("HCR-PPE-002", 50, "Bound Tree Medical", 11),
    ("HCR-WND-001", 30, "MedLine Industries", 5),
    ("HCR-DIAG-001", 60, "MedLine Industries", 3),
    ("HCR-DIAG-002", 10, "Bound Tree Medical", 10),
    ("HCR-MED-001", 30, "Cardinal Health UK", 12),
]

# (supply_sku, quantity, consumption_type, clinic_id)
CONSUMPTIONS = [
    ("HCR-PPE-001", 40, "clinical_use", 1),
    ("HCR-PPE-001", 20, "expiry_waste", 2),
    ("HCR-PPE-002", 20, "clinical_use", 11),
    ("HCR-WND-001", 10, "clinical_use", 5),
    ("HCR-DIAG-002", 10, "expiry_waste", 10),
    ("HCR-MED-001", 10, "clinical_use", 12),
]


def _get_or_create_demo_user() -> str:
    """Return the UUID of a demo inventory user, creating it if needed."""
    email = "inventario.demo@healthcore.com"
    user = get_user_by_email(email)
    if user is None:
        user = create_user(
            UserCreate(
                email=email,
                full_name="Inventario Demo",
                password="HealthCore-2026!",
            )
        )
    return ensure_user_uuid(user["id"])


def _sku_to_id(sku: str, supply_map: dict[str, int]) -> int:
    sid = supply_map.get(sku)
    if sid is None:
        raise ValueError(f"SKU {sku!r} not found in supply_map")
    return sid


def main() -> None:
    print("--- seed_inventory ---")

    SQLModel.metadata.create_all(engine)

    with next(get_db()) as db:
        # ── Check idempotence ────────────────────────────────────────
        existing = (
            db.execute(select(MedicalSupply.sku).where(
                MedicalSupply.sku.in_([s.sku for s in SUPPLIES]))
            )
            .scalars()
            .all()
        )
        if existing:
            print(
                f"Ya sembrado: SKUs {sorted(existing)} ya existen. "
                "No se insertaron duplicados."
            )
            return

        # ── Insert supplies ──────────────────────────────────────────
        supply_map: dict[str, int] = {}
        for supply in SUPPLIES:
            db.add(supply)
        db.flush()  # get IDs without committing yet
        for supply in SUPPLIES:
            supply_map[supply.sku] = supply.id
            print(f"  Supply: {supply.sku} -> id={supply.id}")

        # ── Get / create demo user UUID ──────────────────────────────
        user_uuid = _get_or_create_demo_user()
        print(f"  User UUID: {user_uuid}")

        now = datetime.now(timezone.utc)

        # ── Insert deliveries ────────────────────────────────────────
        for sku, qty, vendor, clinic_id in DELIVERIES:
            delivery = SupplyDelivery(
                supply_id=_sku_to_id(sku, supply_map),
                quantity=qty,
                vendor_name=vendor,
                clinic_id=clinic_id,
                created_at=now,
                user_uuid=user_uuid,
            )
            db.add(delivery)
        print(f"  Deliveries: {len(DELIVERIES)}")

        # ── Insert consumptions ──────────────────────────────────────
        for sku, qty, ctype, clinic_id in CONSUMPTIONS:
            consumption = SupplyConsumption(
                supply_id=_sku_to_id(sku, supply_map),
                quantity=qty,
                consumption_type=ctype,
                clinic_id=clinic_id,
                created_at=now,
                user_uuid=user_uuid,
            )
            db.add(consumption)
        print(f"  Consumptions: {len(CONSUMPTIONS)}")

        db.commit()
        print("  Done.")


if __name__ == "__main__":
    main()
