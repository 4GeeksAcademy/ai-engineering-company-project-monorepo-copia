"""Pydantic schemas for incident CRUD operations."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class IncidentCreate(BaseModel):
    """Request body for creating a new incident."""
    title: str = Field(..., min_length=1, max_length=120,
                       description="Short descriptive title")
    description: str = Field(
        "", description="Full description of the incident")
    category: str = Field(..., description="Model category (clinical_equipment, it_system, billing_error, compliance_breach, patient_experience, staff_issue, facility_issue, referral_issue, other)")
    status: str = Field(...,
                        description="Model status (open, in_progress, resolved, discarded)")
    origin: str = Field(..., description="Origin (customer, branch, internal)")
    branch: str = Field(..., description="Branch code")


class IncidentUpdateStatus(BaseModel):
    """Request body for updating incident status."""
    status: str = Field(..., description="New status value")


class IncidentResponse(BaseModel):
    """Response model for a single incident."""
    id: str
    title: str
    description: str
    category: str
    status: str
    origin: str
    branch: str
    created_at: str
    updated_at: str


class IncidentSummary(BaseModel):
    """Summary statistics for incidents."""
    total: int
    by_status: dict[str, int]
    by_category: dict[str, int]
    by_origin: dict[str, int]
    by_branch: dict[str, int]


class PaginatedIncidents(BaseModel):
    """Paginated list of incidents."""
    items: list[IncidentResponse]
    total: int
    page: int
    per_page: int
    total_pages: int
