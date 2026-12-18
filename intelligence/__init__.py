"""Intelligence module: niche discovery, budget management, and 13-role orchestration."""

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
    "ManualAntigravityProvider",
    "NicheEvaluation",
    "OUTLIER_RATIO_THRESHOLD",
    "ScoredObservation",
    "VideoObservation",
    "can_spend_units",
    "compute_outlier_ratio",
    "compute_request_hash",
    "execute_agent_role",
    "get_ai_provider",
    "get_budget_snapshot",
    "get_or_create_quota_config",
    "lexical_overlap_score",
    "list_agent_roles",
    "make_niche_fingerprint",
    "record_usage",
    "score_niche_opportunity",
]
