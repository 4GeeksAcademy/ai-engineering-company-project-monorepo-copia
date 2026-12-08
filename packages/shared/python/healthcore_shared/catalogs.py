"""Catálogos del modelo Incident (base de datos, API y formulario).

NO mezclar con las constantes del CSV de origen (constants.py).
Los valores aquí definidos son los que usa la tabla `incident`,
la API REST, el formulario frontend y el seed.
"""

# ── 9 categorías del modelo ─────────────────────────────────────────
MODEL_CATEGORIES = (
    "clinical_equipment",
    "it_system",
    "billing_error",
    "compliance_breach",
    "patient_experience",
    "staff_issue",
    "facility_issue",
    "referral_issue",
    "other",
)

# ── 4 estados del ciclo de vida ──────────────────────────────────────
MODEL_STATUSES = (
    "open",
    "in_progress",
    "resolved",
    "discarded",
)

# ── 3 orígenes del incidente ─────────────────────────────────────────
MODEL_ORIGINS = (
    "customer",
    "branch",
    "internal",
)

# ── 14 sedes / branches ──────────────────────────────────────────────
MODEL_BRANCHES = (
    "central",
    "austin_north",
    "dallas_uptown",
    "houston_med_center",
    "san_antonio_west",
    "miami_brickell",
    "miami_doral",
    "orlando_east",
    "tampa_bay",
    "atlanta_midtown",
    "savannah",
    "london_city",
    "london_west",
    "manchester_central",
)

# ── Mapa de transiciones de estado ───────────────────────────────────
# resolved y discarded son estados finales (no se puede salir de ellos).
STATUS_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "open": ("in_progress", "discarded"),
    "in_progress": ("resolved", "discarded"),
    "resolved": (),       # terminal
    "discarded": (),      # terminal
}

# ── Mapa de columnas del modelo → tupla de valores válidos ───────────
_CATALOG_MAP: dict[str, tuple[str, ...]] = {
    "category": MODEL_CATEGORIES,
    "status": MODEL_STATUSES,
    "origin": MODEL_ORIGINS,
    "branch": MODEL_BRANCHES,
}


def validate_incident_field(field: str, value: str | None) -> str | None:
    """Devuelve un mensaje de error si el valor no es válido para el campo,
    o None si es correcto."""
    if value is None or not value.strip():
        return f"{field} is required."
    valid_values = _CATALOG_MAP.get(field)
    if valid_values is not None and value.strip() not in valid_values:
        return f"{field} must be one of: {', '.join(valid_values)}."
    return None
