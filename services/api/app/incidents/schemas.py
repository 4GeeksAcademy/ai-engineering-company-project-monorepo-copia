from pydantic import BaseModel


class GroupStatsResponse(BaseModel):
    count: int
    percentage: float


class SatisfactionResponse(BaseModel):
    closed_cases: int
    scored_cases: int
    average_score: float | None
    score_distribution: dict[str, int]


class AnalysisResponse(BaseModel):
    total_records: int
    valid_records: int
    invalid_records: int
    invalid_by_rule: dict[str, int]
    categories: dict[str, GroupStatsResponse]
    statuses: dict[str, GroupStatsResponse]
    countries: dict[str, GroupStatsResponse]
    satisfaction: SatisfactionResponse