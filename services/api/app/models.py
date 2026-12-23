"""SQLModel ORM models for the HealthCore Suppliers API.

Defines the three core entities: MedicalSupply, SupplyDelivery,
and SupplyConsumption, as specified in the Hito 5 briefing.
"""

from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    pass


class MedicalSupply(SQLModel, table=True):
    """Represents a medical supply item (e.g. gloves, syringes)."""

    __tablename__ = "medical_supplies"  # noqa: ERA001

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(nullable=False)
    sku: str = Field(nullable=False, unique=True, index=True)
    category: str = Field(nullable=False)
    unit: str = Field(nullable=False)
    country: str = Field(nullable=False)  # "US" or "UK"

    # Relationships
    deliveries: list["SupplyDelivery"] = Relationship(back_populates="supply")
    consumptions: list["SupplyConsumption"] = Relationship(back_populates="supply")


class SupplyDelivery(SQLModel, table=True):
    """Records a delivery of a medical supply to a clinic."""

    __tablename__ = "supply_deliveries"  # noqa: ERA001

    id: Optional[int] = Field(default=None, primary_key=True)
    supply_id: int = Field(foreign_key="medical_supplies.id", nullable=False)
    quantity: int = Field(nullable=False)
    vendor_name: str = Field(nullable=False)
    clinic_id: int = Field(nullable=False)  # integer 1-12, NOT a FK
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), nullable=False)
    user_uuid: str = Field(nullable=False)  # from TinyDB; no User model

    # Relationships
    supply: MedicalSupply = Relationship(back_populates="deliveries")


class SupplyConsumption(SQLModel, table=True):
    """Records consumption or waste of a medical supply at a clinic."""

    __tablename__ = "supply_consumptions"  # noqa: ERA001

    id: Optional[int] = Field(default=None, primary_key=True)
    supply_id: int = Field(foreign_key="medical_supplies.id", nullable=False)
    quantity: int = Field(nullable=False)
    consumption_type: str = Field(nullable=False)  # "clinical_use" or "expiry_waste"
    clinic_id: int = Field(nullable=False)  # NOT a FK
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc), nullable=False)
    user_uuid: str = Field(nullable=False)

    # Relationships
    supply: MedicalSupply = Relationship(back_populates="consumptions")
