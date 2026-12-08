"""Funciones de validación de filas CSV (extraídas de analysis.py)."""

from healthcore_shared.constants import (
    CATEGORIES,
    CLINIC_COUNTRY,
    MIN_DESCRIPTION_LENGTH,
    PATIENT_ID_PATTERN,
    SCORES,
    SCORE_PATTERN,
    STATUSES,
)


def _clean(value: str | None) -> str:
    return value.strip() if value is not None else ""


def _parse_score(raw: str) -> int | None:
    if not SCORE_PATTERN.fullmatch(raw):
        return None
    score = int(raw)
    return score if score in SCORES else None


def _row_violations(row: dict) -> list[str]:
    violations: list[str] = []
    if None in row:
        violations.append("malformed_row")

    clinic_id = _clean(row.get("clinic_id"))
    clinic_country = CLINIC_COUNTRY.get(clinic_id)
    if clinic_country is None:
        violations.append("missing_clinic_id")
    elif _clean(row.get("country")) != clinic_country:
        violations.append("country_mismatch")

    if _clean(row.get("category")) not in CATEGORIES:
        violations.append("missing_category")

    if len(_clean(row.get("description"))) < MIN_DESCRIPTION_LENGTH:
        violations.append("empty_description")

    if not PATIENT_ID_PATTERN.fullmatch(_clean(row.get("patient_id"))):
        violations.append("missing_patient_id")

    status = _clean(row.get("status"))
    if status not in STATUSES:
        violations.append("unknown_status")

    raw_score = _clean(row.get("satisfaction_score"))
    if raw_score:
        if _parse_score(raw_score) is None:
            violations.append("score_out_of_range")
    elif status == "CLOSED":
        violations.append("closed_without_score")

    return violations
