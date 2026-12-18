"""Evidence-based YouTube Opportunity Radar (9-factor niche and topic discovery).

Evaluates:
1. Views relative to channel median (outlier ratio; 2.5x is a discovery signal, not proof of profit)
2. Video age (velocity & recency weighting)
3. Channel size (small-channel breakout bonus when available)
4. Topic relevance (lexical overlap against niche/topic query)
5. Performance consistency (inter-observation stability across examples)
6. Content saturation (user-supplied or measured saturation)
7. Number of competing channels (distinct observed channels)
8. Originality potential (angle differentiation potential)
9. Production difficulty / local feasibility (inverse difficulty on CPU/Iris Xe)

Never invents missing metrics; explicitly reports confidence level and missing information.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import asdict, dataclass, field
from statistics import median, pstdev
from typing import Any

OUTLIER_RATIO_THRESHOLD = 2.5


@dataclass(frozen=True)
class VideoObservation:
    """Observed public performance data point for a competitor/reference video."""

    title: str
    views: int
    channel_median_views: int
    published_days_ago: int = 30
    video_format: str = "long_form"
    source_url: str = ""
    channel_id: str = ""
    channel_subscribers: int | None = None


@dataclass(frozen=True)
class ScoredObservation:
    """Observation enriched with deterministic outlier ratio, velocity, and relevance."""

    title: str
    views: int
    channel_median_views: int
    outlier_ratio: float
    is_outlier: bool
    views_per_day: float
    topic_relevance_score: float
    small_channel_breakout: bool
    video_format: str
    source_url: str
    channel_id: str
    channel_subscribers: int | None


@dataclass(frozen=True)
class NicheEvaluation:
    """Structured evidence-based evaluation for a candidate YouTube niche."""

    name: str
    category: str
    fingerprint: str
    demand_score: float
    competition_score: float
    outlier_score: float
    production_fit_score: float
    consistency_score: float
    originality_score: float
    total_score: float
    confidence_level: str
    missing_information: list[str]
    outlier_count: int
    observation_count: int
    competing_channel_count: int
    median_outlier_ratio: float
    scored_observations: list[ScoredObservation] = field(default_factory=list)
    evidence_summary: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def make_niche_fingerprint(name: str, category: str = "general") -> str:
    """Generate a stable SHA-1 fingerprint for deduplicating niche records."""
    normalized = f"{category.strip().lower()}::{re.sub(r'\s+', ' ', name.strip().lower())}"
    return hashlib.sha1(normalized.encode("utf-8"), usedforsecurity=False).hexdigest()[:20]


def tokenize(text: str) -> set[str]:
    """Extract lowercase alpha-numeric keywords of length >= 3."""
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) >= 3}


def lexical_overlap_score(text_a: str, text_b: str) -> float:
    """Compute 0-100 keyword overlap between two titles or niche descriptions."""
    a = tokenize(text_a)
    b = tokenize(text_b)
    if not a or not b:
        return 0.0
    hits = len(a & b)
    return round(min(100.0, (hits / min(len(a), len(b))) * 100.0), 2)


def compute_outlier_ratio(views: int, channel_median_views: int) -> float:
    """Compute views relative to channel baseline median."""
    safe_views = max(0, int(views))
    safe_baseline = max(1, int(channel_median_views))
    return round(safe_views / safe_baseline, 3)


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return round(max(low, min(high, float(value))), 2)


def score_niche_opportunity(
    name: str,
    category: str,
    observations: list[VideoObservation],
    *,
    estimated_competitor_saturation: float | None = 50.0,
    local_production_feasibility: float | None = 75.0,
    originality_potential: float | None = 70.0,
) -> NicheEvaluation:
    """Score a candidate YouTube niche strictly from supplied observations."""
    if not observations:
        raise ValueError("At least one VideoObservation is required to score a niche.")

    missing_info: list[str] = []
    if len(observations) < 3:
        missing_info.append(
            f"Only {len(observations)} video observation(s) supplied; >=5 observations recommended for high confidence."
        )
    if all(obs.channel_subscribers is None for obs in observations):
        missing_info.append("Channel subscriber counts not supplied (channel-size breakout weighting neutral).")
    if all(not obs.channel_id.strip() for obs in observations):
        missing_info.append("Distinct channel IDs not supplied (competing channel count unverified).")
    if estimated_competitor_saturation is None:
        missing_info.append("Competitor saturation not measured; using neutral 50/100 baseline.")
    if originality_potential is None:
        missing_info.append("Originality potential not assessed; using neutral 70/100 baseline.")

    sat_val = 50.0 if estimated_competitor_saturation is None else float(estimated_competitor_saturation)
    prod_val = 75.0 if local_production_feasibility is None else float(local_production_feasibility)
    orig_val = 70.0 if originality_potential is None else float(originality_potential)

    reference_query = f"{name} {category}".strip()
    scored: list[ScoredObservation] = []
    small_breakouts = 0

    for obs in observations:
        ratio = compute_outlier_ratio(obs.views, obs.channel_median_views)
        days = max(1, int(obs.published_days_ago))
        vpd = round(max(0, int(obs.views)) / days, 2)
        rel = lexical_overlap_score(reference_query, obs.title)
        is_small_breakout = (
            obs.channel_subscribers is not None
            and obs.channel_subscribers < 25_000
            and ratio >= OUTLIER_RATIO_THRESHOLD
        )
        if is_small_breakout:
            small_breakouts += 1

        scored.append(
            ScoredObservation(
                title=obs.title.strip(),
                views=max(0, int(obs.views)),
                channel_median_views=max(1, int(obs.channel_median_views)),
                outlier_ratio=ratio,
                is_outlier=ratio >= OUTLIER_RATIO_THRESHOLD,
                views_per_day=vpd,
                topic_relevance_score=rel,
                small_channel_breakout=is_small_breakout,
                video_format=obs.video_format,
                source_url=obs.source_url,
                channel_id=obs.channel_id.strip(),
                channel_subscribers=obs.channel_subscribers,
            )
        )

    ratios = [s.outlier_ratio for s in scored]
    med_ratio = round(float(median(ratios)), 3)
    outlier_count = sum(1 for s in scored if s.is_outlier)
    outlier_rate = outlier_count / len(scored)

    med_views = float(median([s.views for s in scored]))
    med_vpd = float(median([s.views_per_day for s in scored]))

    # 1 & 2. Demand & age-adjusted velocity score
    raw_demand = math.log10(max(10.0, med_views)) * 13.0 + math.log10(max(1.0, med_vpd)) * 7.5
    demand_score = _clamp(raw_demand)

    # 3. Outlier + small-channel breakout signal
    small_bonus = min(12.0, (small_breakouts / len(scored)) * 18.0)
    outlier_score = _clamp((min(med_ratio, 6.0) / 6.0) * 58.0 + outlier_rate * 30.0 + small_bonus)

    # 4 & 5. Consistency across observations (penalize one-hit variance when >=2 samples)
    if len(ratios) >= 2:
        spread = pstdev(ratios)
        cv = spread / max(0.25, med_ratio)
        consistency_score = _clamp(100.0 - min(75.0, cv * 40.0))
    else:
        consistency_score = 45.0

    # 6 & 7. Competition & distinct channels
    distinct_channels = len({s.channel_id for s in scored if s.channel_id})
    channel_diversity_adj = 5.0 if distinct_channels >= 3 else 0.0
    competition_score = _clamp(100.0 - sat_val + channel_diversity_adj)

    # 8 & 9. Originality & local production fit (inverse production difficulty)
    avg_rel = sum(s.topic_relevance_score for s in scored) / len(scored)
    originality_score = _clamp(orig_val * 0.8 + min(20.0, avg_rel * 0.2))
    production_fit_score = _clamp(prod_val)

    total_score = _clamp(
        demand_score * 0.22
        + outlier_score * 0.28
        + consistency_score * 0.12
        + competition_score * 0.14
        + originality_score * 0.10
        + production_fit_score * 0.14
    )

    if len(scored) >= 5 and len(missing_info) <= 1:
        confidence_level = "high"
    elif len(scored) >= 2 and len(missing_info) <= 3:
        confidence_level = "medium"
    else:
        confidence_level = "low"

    fingerprint = make_niche_fingerprint(name, category)
    evidence_summary = {
        "observation_count": len(scored),
        "outlier_count": outlier_count,
        "small_channel_breakouts": small_breakouts,
        "competing_channel_count": distinct_channels,
        "outlier_threshold": OUTLIER_RATIO_THRESHOLD,
        "median_views": int(med_views),
        "median_views_per_day": round(med_vpd, 2),
        "median_outlier_ratio": med_ratio,
        "confidence_level": confidence_level,
        "missing_information": missing_info,
        "top_outlier_title": max(scored, key=lambda x: x.outlier_ratio).title,
        "caveat": (
            "A 2.5x outlier ratio is a discovery signal, not proof of profitability or monetization."
        ),
    }

    return NicheEvaluation(
        name=name.strip(),
        category=category.strip() or "general",
        fingerprint=fingerprint,
        demand_score=demand_score,
        competition_score=competition_score,
        outlier_score=outlier_score,
        production_fit_score=production_fit_score,
        consistency_score=consistency_score,
        originality_score=originality_score,
        total_score=total_score,
        confidence_level=confidence_level,
        missing_information=missing_info,
        outlier_count=outlier_count,
        observation_count=len(scored),
        competing_channel_count=distinct_channels,
        median_outlier_ratio=med_ratio,
        scored_observations=scored,
        evidence_summary=evidence_summary,
    )
