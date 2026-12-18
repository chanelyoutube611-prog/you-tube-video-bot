"""Intelligence module: Opportunity Radar, Backtesting, Budget Management, and 13-Role Orchestration."""

from intelligence.backtesting import (
    HistoricalSnapshotRow,
    PointInTimeFeatureRow,
    generate_synthetic_benchmark_dataset,
    parse_and_validate_dataset,
    parse_csv_dataset,
    run_historical_backtest,
)
from intelligence.budget import (
    BudgetSnapshot,
    can_spend_units,
    compute_request_hash,
    get_budget_snapshot,
    get_or_create_quota_config,
    record_usage,
)
from intelligence.niche_discovery import (
    OUTLIER_RATIO_THRESHOLD,
    NicheEvaluation,
    ScoredObservation,
    VideoObservation,
    compute_outlier_ratio,
    lexical_overlap_score,
    make_niche_fingerprint,
    score_niche_opportunity,
)
from intelligence.orchestrator import AGENT_ROLES, execute_agent_role, list_agent_roles
from intelligence.provider import (
    AIProvider,
    GeminiAdapterBoundary,
    ManualAntigravityProvider,
    get_ai_provider,
)

__all__ = [
    "AGENT_ROLES",
    "AIProvider",
    "BudgetSnapshot",
    "GeminiAdapterBoundary",
    "HistoricalSnapshotRow",
    "ManualAntigravityProvider",
    "NicheEvaluation",
    "OUTLIER_RATIO_THRESHOLD",
    "PointInTimeFeatureRow",
    "ScoredObservation",
    "VideoObservation",
    "can_spend_units",
    "compute_outlier_ratio",
    "compute_request_hash",
    "execute_agent_role",
    "generate_synthetic_benchmark_dataset",
    "get_ai_provider",
    "get_budget_snapshot",
    "get_or_create_quota_config",
    "lexical_overlap_score",
    "list_agent_roles",
    "make_niche_fingerprint",
    "parse_and_validate_dataset",
    "parse_csv_dataset",
    "record_usage",
    "run_historical_backtest",
    "score_niche_opportunity",
]
