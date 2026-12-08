"""healthcore_shared — catálogos, validación y modelos compartidos de HealthCore.

Exporta todo lo necesario para que analysis.py, db.py, seed, API y frontend
reutilicen las mismas constantes y lógica sin duplicar.
"""

from healthcore_shared.constants import (
    CATEGORIES as CSV_CATEGORIES,
    CLINIC_COUNTRY,
    COUNTRIES,
    EXTRA_RULES,
    INVALID_RULES,
    MIN_DESCRIPTION_LENGTH,
    PATIENT_ID_PATTERN,
    REQUIRED_COLUMNS,
    SCORES,
    SCORE_PATTERN,
    STATUSES as CSV_STATUSES,
)

from healthcore_shared.catalogs import (
    MODEL_BRANCHES,
    MODEL_CATEGORIES,
    MODEL_ORIGINS,
    MODEL_STATUSES,
    STATUS_TRANSITIONS,
    validate_incident_field,
)

from healthcore_shared.models import AnalysisResult, CSVAnalysisError
from healthcore_shared.validation import _clean, _parse_score, _row_violations

__all__ = [
    # constants
    "CLINIC_COUNTRY",
    "COUNTRIES",
    "CSV_CATEGORIES",
    "CSV_STATUSES",
    "EXTRA_RULES",
    "INVALID_RULES",
    "MIN_DESCRIPTION_LENGTH",
    "PATIENT_ID_PATTERN",
    "REQUIRED_COLUMNS",
    "SCORES",
    "SCORE_PATTERN",
    # catalogs
    "MODEL_BRANCHES",
    "MODEL_CATEGORIES",
    "MODEL_ORIGINS",
    "MODEL_STATUSES",
    "STATUS_TRANSITIONS",
    "validate_incident_field",
    # models
    "AnalysisResult",
    "CSVAnalysisError",
    # validation
    "_clean",
    "_parse_score",
    "_row_violations",
]
