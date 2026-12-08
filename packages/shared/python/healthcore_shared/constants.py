"""Constantes del CSV de incidentes (origen de datos)."""

import re


REQUIRED_COLUMNS = (
    "incident_id",
    "date",
    "clinic_id",
    "country",
    "category",
    "description",
    "status",
    "patient_id",
)
CLINIC_COUNTRY = {
    "US-TX-01": "US",
    "US-TX-02": "US",
    "US-TX-03": "US",
    "US-FL-01": "US",
    "US-FL-02": "US",
    "US-FL-03": "US",
    "US-GA-01": "US",
    "US-GA-02": "US",
    "US-GA-03": "US",
    "UK-LON-01": "UK",
    "UK-LON-02": "UK",
    "UK-MAN-01": "UK",
}
COUNTRIES = ("US", "UK")
CATEGORIES = ("APPOINTMENT", "BILLING", "CLINICAL_CARE",
              "ACCESSIBILITY", "ADMINISTRATIVE")
STATUSES = ("OPEN", "CLOSED", "DISCARDED")
SCORES = (1, 2, 3, 4, 5)
MIN_DESCRIPTION_LENGTH = 5
PATIENT_ID_PATTERN = re.compile(r"PAT-[0-9]{6}")
SCORE_PATTERN = re.compile(r"[0-9]+")

# Briefing rules, in report order.
INVALID_RULES = (
    "missing_clinic_id",
    "country_mismatch",
    "missing_category",
    "empty_description",
    "missing_patient_id",
    "closed_without_score",
    "score_out_of_range",
)
# Not in the briefing; only reported when they occur.
EXTRA_RULES = ("unknown_status", "malformed_row")
