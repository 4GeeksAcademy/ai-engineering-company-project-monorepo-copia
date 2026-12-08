"""Incidents router — analysis + CRUD endpoints."""

import sqlite3

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import Response

from api.core.audit import audit
from api.incidents.analysis import AnalysisResult, CSVAnalysisError, analyze_csv
from api.incidents.crud import (
    create_incident,
    get_incident,
    get_summary,
    list_incidents,
    update_incident_status,
)
from api.incidents.schemas import (
    IncidentCreate,
    IncidentUpdateStatus,
)


router = APIRouter(prefix="/api/incidents", tags=["incidents"])
latest_result: AnalysisResult | None = None
ANON = "anonymous"


# ── CSV analysis (existing) ───────────────────────────────────────

@router.post("/analyze")
async def analyze_incidents(
    request: Request,
    file: UploadFile | None = File(None),
) -> dict:
    global latest_result

    if file is None or not file.filename:
        audit("incidents.analyze", "rejected", request, ANON, "sin fichero")
        raise HTTPException(
            status_code=400, detail="Debes seleccionar un fichero CSV.")
    if not file.filename.lower().endswith(".csv"):
        audit("incidents.analyze", "rejected",
              request, ANON, "extension no valida")
        raise HTTPException(
            status_code=400, detail="El fichero debe tener extensión .csv.")

    content = await file.read()
    try:
        result = analyze_csv(content)
    except CSVAnalysisError as error:
        audit("incidents.analyze", "rejected", request, ANON, "CSV no valido")
        raise HTTPException(status_code=400, detail=str(error)) from error
    finally:
        await file.close()

    latest_result = result
    audit("incidents.analyze", "success", request, ANON)
    return result.to_dict()


@router.get("/results/export")
def export_results(request: Request) -> Response:
    if latest_result is None:
        audit("incidents.export", "not_found", request, ANON)
        raise HTTPException(
            status_code=404,
            detail="Todavía no hay resultados. Analiza un CSV primero.",
        )

    audit("incidents.export", "success", request, ANON)
    return Response(
        content=latest_result.to_csv(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="resultados_healthcore.csv"'},
    )


# ── CRUD endpoints ────────────────────────────────────────────────

@router.post("", status_code=201)
def create(request: Request, body: IncidentCreate) -> dict:
    """Create a new incident with an auto-generated ID."""
    try:
        incident = create_incident(
            title=body.title,
            description=body.description,
            category=body.category,
            status=body.status,
            origin=body.origin,
            branch=body.branch,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    audit("incidents.create", "success", request,
          ANON, incident.get("id", "N/A"))
    return incident


@router.get("")
def list_all(
    request: Request,
    category: str | None = None,
    status: str | None = None,
    origin: str | None = None,
    branch: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """List incidents with optional filters and pagination."""
    audit("incidents.list", "success", request, ANON)
    return list_incidents(
        category=category,
        status=status,
        origin=origin,
        branch=branch,
        page=page,
        per_page=per_page,
    )


# ── Summary MUST be declared BEFORE /{id} to avoid route clash ────

@router.get("/summary")
def summary(request: Request) -> dict:
    """Aggregate statistics for all incidents."""
    audit("incidents.summary", "success", request, ANON)
    return get_summary()


@router.get("/{incident_id}")
def get_one(request: Request, incident_id: str) -> dict:
    """Get a single incident by ID."""
    incident = get_incident(incident_id)
    if incident is None:
        audit("incidents.get", "not_found", request, ANON, incident_id)
        raise HTTPException(status_code=404, detail="Incident not found")
    audit("incidents.get", "success", request, ANON, incident_id)
    return incident


@router.patch("/{incident_id}/status")
def update_status(
    request: Request,
    incident_id: str,
    body: IncidentUpdateStatus,
) -> dict:
    """Update the status of an incident with transition validation."""
    try:
        incident = update_incident_status(incident_id, body.status)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    if incident is None:
        audit("incidents.update_status", "not_found", request, ANON, incident_id)
        raise HTTPException(status_code=404, detail="Incident not found")

    audit("incidents.update_status", "success", request, ANON, incident_id)
    return incident
