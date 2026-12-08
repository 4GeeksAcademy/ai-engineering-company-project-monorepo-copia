"""Modelos de datos compartidos para el análisis de incidentes."""

import csv
import io
from collections import Counter
from dataclasses import dataclass
from typing import Any


def _percentage(count: int, total: int) -> float:
    return round(count * 100 / total, 1) if total else 0.0


@dataclass(frozen=True)
class AnalysisResult:
    total_records: int
    valid_records: int
    invalid_records: int
    invalid_by_rule: dict[str, int]
    categories: dict[str, int]
    statuses: dict[str, int]
    countries: dict[str, int]
    closed_cases: int
    scored_cases: int
    average_score: float | None
    score_distribution: dict[int, int]

    def to_dict(self) -> dict[str, Any]:
        def breakdown(values: dict[str, int]) -> dict[str, dict[str, float]]:
            return {
                key: {"count": count, "percentage": _percentage(
                    count, self.valid_records)}
                for key, count in values.items()
            }

        return {
            "total_records": self.total_records,
            "valid_records": self.valid_records,
            "invalid_records": self.invalid_records,
            "invalid_by_rule": self.invalid_by_rule,
            "categories": breakdown(self.categories),
            "statuses": breakdown(self.statuses),
            "countries": breakdown(self.countries),
            "satisfaction": {
                "closed_cases": self.closed_cases,
                "scored_cases": self.scored_cases,
                "average_score": self.average_score,
                "score_distribution": {str(score): count for score, count in self.score_distribution.items()},
            },
        }

    def to_csv(self) -> str:
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(("metric", "value", "percentage"))
        writer.writerow(("total_records", self.total_records, ""))
        writer.writerow(("valid_records", self.valid_records, ""))
        writer.writerow(("invalid_records", self.invalid_records, ""))
        for rule, count in self.invalid_by_rule.items():
            writer.writerow((f"invalid_{rule}", count, ""))
        for prefix, values in (
            ("category", self.categories),
            ("status", self.statuses),
            ("country", self.countries),
        ):
            for key, count in values.items():
                writer.writerow((f"{prefix}_{key}", count,
                                _percentage(count, self.valid_records)))
        writer.writerow(("closed_cases", self.closed_cases, ""))
        writer.writerow(("scored_cases", self.scored_cases, ""))
        writer.writerow(
            ("avg_satisfaction", "" if self.average_score is None else f"{self.average_score:.2f}", ""))
        for score, count in self.score_distribution.items():
            writer.writerow((f"score_{score}", count, ""))
        return output.getvalue()


class CSVAnalysisError(ValueError):
    """Raised when the CSV cannot be analyzed. Messages never contain cell values."""
