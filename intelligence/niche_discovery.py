"""Evidence-based YouTube niche discovery and outlier opportunity radar.

Uses deterministic scoring (0 AI units) inspired by outlier-ratio channel research:
- Outlier ratio = video_views / channel_median_views (>= 2.5x signals breakout demand)
- Lexical keyword overlap = token intersection over smaller token set (0-100)
- Composite niche score blends demand, outlier rate, manageable competition, and local
  production feasibility without promising monetization or fabricating evidence.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import asdict, dataclass, field
from statistics import median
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


@dataclass(frozen=True)
class ScoredObservation:
    """Observation enriched with deterministic outlier ratio and velocity."""

    title: str
    views: int
    channel_median_views: int
    outlier_ratio: float
    is_outlier: bool
    views_per_day: float
    video_format: str
    source_url: str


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
    total_score: float
    outlier_count: int
    observation_count: int
    median_outlier_ratio: float
    scored_observations: list[ScoredObservation] = field(default_factory=list)
    evidence_summary: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def make_niche_fingerprint(name: str, category: str = "general") -> str:
    """Generate a stable SHA-1 fingerprint for deduplicating niche records."""
    normalized = f"{category.strip().lower()}::{re.sub(r'\s+', ' ', name.strip().lower())}"
    return hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:20]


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
    estimated_competitor_saturation: float = 50.0,
    local_production_feasibility: float = 75.0,
) -> NicheEvaluation:
    """Score a candidate YouTube niche strictly from supplied observations.

    Parameters
    ----------
    estimated_competitor_saturation:
        0 (uncontested) to 100 (heavily saturated). Converted into competition_score
        where higher = more attractive / less saturated.
    local_production_feasibility:
        0 to 100 rating of how cleanly this niche can be produced locally on CPU/Iris Xe
        at EUR 0/month (e.g. explainer/documentary/screen-based vs high-cost live shoots).
    """
    if not observations:
        raise ValueError("At least one VideoObservation is required to score a niche.")

    scored: list[ScoredObservation] = []
    for obs in observations:
        ratio = compute_outlier_ratio(obs.views, obs.channel_median_views)
        days = max(1, int(obs.published_days_ago))
        scored.append(
            ScoredObservation(
                title=obs.title.strip(),
                views=max(0, int(obs.views)),
                channel_median_views=max(1, int(obs.channel_median_views)),
                outlier_ratio=ratio,
                is_outlier=ratio >= OUTLIER_RATIO_THRESHOLD,
                views_per_day=round(max(0, int(obs.views)) / days, 2),
                video_format=obs.video_format,
                source_url=obs.source_url,
            )
        )

    ratios = [s.outlier_ratio for s in scored]
    med_ratio = round(float(median(ratios)), 3)
    outlier_count = sum(1 for s in scored if s.is_outlier)
    outlier_rate = outlier_count / len(scored)

    med_views = float(median([s.views for s in scored]))
    # Logarithmic demand scale: 1k views -> ~30, 10k -> ~50, 100k -> ~75, 1M -> ~100
    demand_score = _clamp(math.log10(max(10.0, med_views)) * 16.5)

    # Outlier score blends median outlier ratio and fraction of breakout clips
    outlier_score = _clamp((min(med_ratio, 6.0) / 6.0) * 65.0 + outlier_rate * 35.0)

    # Higher competition_score means lower saturation (more room to enter)
    competition_score = _clamp(100.0 - float(estimated_competitor_saturation))
    production_fit_score = _clamp(float(local_production_feasibility))

    total_score = _clamp(
        demand_score * 0.30
        + outlier_score * 0.35
        + competition_score * 0.20
        + production_fit_score * 0.15
    )

    fingerprint = make_niche_fingerprint(name, category)
    evidence_summary = {
        "observation_count": len(scored),
        "outlier_count": outlier_count,
        "outlier_threshold": OUTLIER_RATIO_THRESHOLD,
        "median_views": int(med_views),
        "median_outlier_ratio": med_ratio,
        "top_outlier_title": max(scored, key=lambda x: x.outlier_ratio).title,
        "caveat": "Scores reflect supplied evidence only and do not guarantee YouTube views or monetization.",
    }

    return NicheEvaluation(
        name=name.strip(),
        category=category.strip() or "general",
        fingerprint=fingerprint,
        demand_score=demand_score,
        competition_score=competition_score,
        outlier_score=outlier_score,
        production_fit_score=production_fit_score,
        total_score=total_score,
        outlier_count=outlier_count,
        observation_count=len(scored),
        median_outlier_ratio=med_ratio,
        scored_observations=scored,
        evidence_summary=evidence_summary,
    )
