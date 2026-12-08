"""Incident analysis per scripts/incidents-BRIEFING.es.md; patient_id is only format-checked, never kept.

Re-exports everything from healthcore_shared so existing imports in scripts/analyze.py,
router.py and tests continue to work unmodified.
"""

import csv
import io
import sys
from collections import Counter
from pathlib import Path

# ── Ensure the shared package is importable ──────────────────────
_SHARED_PATH = Path(__file__).resolve(
).parents[5] / "packages" / "shared" / "python"
if str(_SHARED_PATH) not in sys.path:
    sys.path.insert(0, str(_SHARED_PATH))

from healthcore_shared import (  # noqa: E402
    _clean,
    _parse_score,
    _row_violations,
    AnalysisResult,
    CSVAnalysisError,
    CSV_CATEGORIES as CATEGORIES,
    CSV_STATUSES as STATUSES,
    CLINIC_COUNTRY,
    COUNTRIES,
    EXTRA_RULES,
    INVALID_RULES,
    MIN_DESCRIPTION_LENGTH,
    PATIENT_ID_PATTERN,
    REQUIRED_COLUMNS,
    SCORES,
    SCORE_PATTERN,
)


def analyze_csv(content: bytes | str) -> AnalysisResult:
    if isinstance(content, bytes):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise CSVAnalysisError(
                "El fichero debe estar codificado en UTF-8.") from None
    else:
        text = content.lstrip("\ufeff")

    if not text.strip():
        raise CSVAnalysisError("El fichero CSV está vacío.")

    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    try:
        headers = reader.fieldnames
    except csv.Error:
        raise CSVAnalysisError(
            "No se pudo leer la fila de encabezados del CSV.") from None

    if not headers:
        raise CSVAnalysisError("El CSV debe incluir una fila de encabezados.")
    if len(headers) != len(set(headers)):
        raise CSVAnalysisError(
            "El CSV contiene nombres de columna duplicados.")
    missing_columns = [
        column for column in REQUIRED_COLUMNS if column not in headers]
    if missing_columns:
        raise CSVAnalysisError(
            "Faltan columnas obligatorias: " + ", ".join(missing_columns))

    total = 0
    invalid = 0
    rule_counts: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    statuses: Counter[str] = Counter()
    countries: Counter[str] = Counter()
    score_counts: Counter[int] = Counter()

    try:
        for row in reader:
            if all(value is None or not str(value).strip() for value in row.values()):
                continue
            total += 1
            violations = _row_violations(row)
            if violations:
                invalid += 1
                rule_counts.update(violations)
                continue
            categories[_clean(row["category"])] += 1
            status = _clean(row["status"])
            statuses[status] += 1
            countries[_clean(row["country"])] += 1
            if status == "CLOSED":
                score_counts[_parse_score(
                    _clean(row.get("satisfaction_score")))] += 1
    except csv.Error:
        # csv.Error text can quote cell content, so only the line number is reported.
        raise CSVAnalysisError(
            f"El CSV tiene una estructura incorrecta cerca de la línea {reader.line_num}."
        ) from None

    if total == 0:
        raise CSVAnalysisError("El CSV no contiene registros para analizar.")

    invalid_by_rule = {rule: rule_counts[rule] for rule in INVALID_RULES}
    invalid_by_rule.update({rule: rule_counts[rule] for rule in EXTRA_RULES})
    scored_cases = sum(score_counts.values())
    closed_cases = statuses["CLOSED"]
    average = (
        round(sum(score * count for score,
              count in score_counts.items()) / scored_cases, 2)
        if scored_cases
        else None
    )

    return AnalysisResult(
        total_records=total,
        valid_records=total - invalid,
        invalid_records=invalid,
        invalid_by_rule=invalid_by_rule,
        categories={category: categories[category] for category in CATEGORIES},
        statuses={status: statuses[status] for status in STATUSES},
        countries={country: countries[country] for country in COUNTRIES},
        closed_cases=closed_cases,
        scored_cases=scored_cases,
        average_score=average,
        score_distribution={score: score_counts[score] for score in SCORES},
    )
