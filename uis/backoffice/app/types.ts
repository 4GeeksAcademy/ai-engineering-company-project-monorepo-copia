export type GroupStats = Record<string, { count: number; percentage: number }>;

export type AnalysisResult = {
  total_records: number;
  valid_records: number;
  invalid_records: number;
  invalid_by_rule: Record<string, number>;
  categories: GroupStats;
  statuses: GroupStats;
  countries: GroupStats;
  satisfaction: {
    closed_cases: number;
    scored_cases: number;
    average_score: number | null;
    score_distribution: Record<string, number>;
  };
};