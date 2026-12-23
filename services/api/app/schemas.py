"""Pydantic v2 request/response schemas for the HealthCore Suppliers API.

Defines the read (response) and create (request) schemas for the
Hito 5 inventory endpoints, using Literal types for strict validation
that yields HTTP 422 on invalid values.
"""

from datetime import datetime
from typing import Literal

from pydantic import Field
from sqlmodel import SQLModel


# ──────────────────────────────────────────────
#  Response schemas (GET)
# ──────────────────────────────────────────────


class MedicalSupplyRead(SQLModel):
    """Response schema for a medical supply, including computed stock."""

    id: int
    name: str
    sku: str
    category: str
    unit: str
    country: str
    current_stock: int  # computed field — only appears here


class SupplyDeliveryRead(SQLModel):
    """Response schema for a supply delivery record."""

    id: int
    supply_id: int
    quantity: int
    vendor_name: str
    clinic_id: int
    created_at: datetime
    user_uuid: str


class SupplyConsumptionRead(SQLModel):
    """Response schema for a supply consumption/waste record."""

    id: int
    supply_id: int
    quantity: int
    consumption_type: str
    clinic_id: int
    created_at: datetime
    user_uuid: str


class OrderRead(SQLModel):
    """Response schema for the combined orders feed (GET /inventory/orders).

    Unifies a delivery or consumption movement with the related supply
    metadata.
    """

    movement_type: Literal["delivery", "consumption"]
    # Movement fields
    movement_id: int
    supply_id: int
    quantity: int
    clinic_id: int
    created_at: datetime
    user_uuid: str
    # Delivery-specific (empty string if consumption)
    vendor_name: str = ""
    # Consumption-specific (empty string if delivery)
    consumption_type: str = ""
    # Enriched supply info
    supply_name: str
    supply_sku: str


# ──────────────────────────────────────────────
#  Request schemas (POST)
# ──────────────────────────────────────────────


class MedicalSupplyCreate(SQLModel):
    """Request schema for creating a new medical supply.

    Validates category, unit, and country against allowed values
    using Literal types → automatic HTTP 422 on invalid input.
    """

    name: str
    sku: str
    category: Literal["ppe", "wound_care", "diagnostics", "medications", "consumables"]
    unit: Literal["box", "unit", "pack", "vial"]
    country: Literal["US", "UK"]


class SupplyDeliveryCreate(SQLModel):
    """Request schema for recording a supply delivery.

    user_uuid is NOT included — it is extracted from the JWT token
    in the endpoint handler.
    """

    supply_id: int
    quantity: int = Field(gt=0, description="Must be greater than 0")
    vendor_name: str
    clinic_id: int = Field(ge=1, le=12, description="Clinic ID between 1 and 12")


class SupplyConsumptionCreate(SQLModel):
    """Request schema for recording a supply consumption or waste.

    user_uuid is NOT included — it is extracted from the JWT token
    in the endpoint handler.
    """

    supply_id: int
    quantity: int = Field(gt=0, description="Must be greater than 0")
    consumption_type: Literal["clinical_use", "expiry_waste"]
    clinic_id: int = Field(ge=1, le=12, description="Clinic ID between 1 and 12")
