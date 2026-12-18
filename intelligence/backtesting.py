"""Historical Backtesting Engine for the YouTube Opportunity Radar.

Evaluates historical YouTube content-opportunity predictions (NOT financial trading).

Strict Anti-Leakage Architecture:
1. Every historical record carries `prediction_timestamp` and strictly later `outcome_timestamp`.
2. Records with `outcome_timestamp <= prediction_timestamp` fail validation.
3. During scoring, predictors receive ONLY `PointInTimeFeatureRow` objects that physically
   exclude `realized_future_views` and `outcome_timestamp`.
4. In walk-forward and time-split evaluation, prior niche statistics are computed exclusively
   from past records whose `outcome_timestamp <= current_prediction_timestamp` (strict horizon
   isolation — not even overlapping outcomes leak into priors).

Compares:
1. `random_baseline` (deterministic seeded shuffle)
2. `simple_views_to_median` (`observed_views / channel_median` at prediction time)
3. `opportunity_radar` (multi-factor point-in-time velocity, channel-size breakout,
   saturation, topic relevance, and strictly-past niche consistency)
"""

from __future__ import annotations

import csv
import io
import math
import random
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from statistics import mean, median, pstdev
from typing import Any

from intelligence.niche_discovery import lexical_overlap_score


@dataclass(frozen=True)
class HistoricalSnapshotRow:
    """Validated historical YouTube video snapshot with strict prediction -> outcome horizon."""

    video_id: str
    title: str
    niche: str
    channel_id: str
    channel_subscribers: int | None
    prediction_timestamp: str
    video_age_days: float
    observed_views: int
    channel_median_views: int
    saturation_estimate: float
    production_feasibility: float
    outcome_timestamp: str
    realized_future_views: int


@dataclass(frozen=True)
class PointInTimeFeatureRow:
    """Leakage-proof feature view: contains ONLY fields observable at prediction_timestamp."""

    video_id: str
    title: str
    niche: str
    channel_id: str
    channel_subscribers: int | None
    prediction_timestamp: str
    video_age_days: float
    observed_views: int
    channel_median_views: int
    saturation_estimate: float
    production_feasibility: float


def _parse_iso(ts: str) -> datetime:
    cleaned = ts.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_point_in_time(row: HistoricalSnapshotRow) -> PointInTimeFeatureRow:
    return PointInTimeFeatureRow(
        video_id=row.video_id,
        title=row.title,
        niche=row.niche,
        channel_id=row.channel_id,
        channel_subscribers=row.channel_subscribers,
        prediction_timestamp=row.prediction_timestamp,
        video_age_days=row.video_age_days,
        observed_views=row.observed_views,
        channel_median_views=row.channel_median_views,
        saturation_estimate=row.saturation_estimate,
        production_feasibility=row.production_feasibility,
    )


def parse_and_validate_dataset(
    raw_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Validate historical snapshot rows, drop duplicates, handle missing optional fields,
    and enforce `outcome_timestamp > prediction_timestamp` anti-leakage rules.
    """
    seen_keys: set[tuple[str, str]] = set()
    valid_rows: list[HistoricalSnapshotRow] = []
    duplicate_count = 0
    missing_field_count = 0
    rejected_leakage_count = 0
    validation_errors: list[str] = []

    required = (
        "video_id",
        "title",
        "niche",
        "channel_id",
        "prediction_timestamp",
        "video_age_days",
        "observed_views",
        "channel_median_views",
        "outcome_timestamp",
        "realized_future_views",
    )

    for idx, item in enumerate(raw_records):
        if not isinstance(item, dict):
            validation_errors.append(f"Row {idx}: not an object")
            continue

        missing_req = [k for k in required if item.get(k) in (None, "")]
        if missing_req:
            missing_field_count += 1
            validation_errors.append(f"Row {idx}: missing required fields {missing_req}")
            continue

        vid = str(item["video_id"]).strip()
        pred_ts_raw = str(item["prediction_timestamp"]).strip()
        out_ts_raw = str(item["outcome_timestamp"]).strip()

        dedup_key = (vid, pred_ts_raw)
        if dedup_key in seen_keys:
            duplicate_count += 1
            continue
        seen_keys.add(dedup_key)

        try:
            pred_dt = _parse_iso(pred_ts_raw)
            out_dt = _parse_iso(out_ts_raw)
            if out_dt <= pred_dt:
                rejected_leakage_count += 1
                validation_errors.append(
                    f"Row {idx} ({vid}): outcome_timestamp ({out_ts_raw}) <= prediction_timestamp ({pred_ts_raw})"
                )
                continue

            subs_raw = item.get("channel_subscribers")
            if subs_raw in (None, ""):
                missing_field_count += 1
                subs_val = None
            else:
                subs_val = max(0, int(float(subs_raw)))

            sat_raw = item.get("saturation_estimate")
            if sat_raw in (None, ""):
                missing_field_count += 1
                sat_val = 50.0
            else:
                sat_val = max(0.0, min(100.0, float(sat_raw)))

            feas_raw = item.get("production_feasibility")
            feas_val = 75.0 if feas_raw in (None, "") else max(0.0, min(100.0, float(feas_raw)))

            valid_rows.append(
                HistoricalSnapshotRow(
                    video_id=vid,
                    title=str(item["title"]).strip(),
                    niche=str(item["niche"]).strip(),
                    channel_id=str(item["channel_id"]).strip(),
                    channel_subscribers=subs_val,
                    prediction_timestamp=pred_dt.isoformat(),
                    video_age_days=max(0.25, float(item["video_age_days"])),
                    observed_views=max(0, int(float(item["observed_views"]))),
                    channel_median_views=max(1, int(float(item["channel_median_views"]))),
                    saturation_estimate=sat_val,
                    production_feasibility=feas_val,
                    outcome_timestamp=out_dt.isoformat(),
                    realized_future_views=max(0, int(float(item["realized_future_views"]))),
                )
            )
        except (ValueError, TypeError) as exc:
            validation_errors.append(f"Row {idx}: parse error ({exc})")

    valid_rows.sort(key=lambda r: _parse_iso(r.prediction_timestamp))

    earliest = valid_rows[0].prediction_timestamp if valid_rows else ""
    latest = valid_rows[-1].prediction_timestamp if valid_rows else ""
    channels = sorted({r.channel_id for r in valid_rows})
    niches = sorted({r.niche for r in valid_rows})

    return {
        "total_input_records": len(raw_records),
        "valid_record_count": len(valid_rows),
        "duplicate_count": duplicate_count,
        "missing_field_count": missing_field_count,
        "rejected_leakage_count": rejected_leakage_count,
        "earliest_timestamp": earliest,
        "latest_timestamp": latest,
        "distinct_channels": len(channels),
        "distinct_niches": len(niches),
        "validation_errors": validation_errors[:25],
        "records": [asdict(r) for r in valid_rows],
    }


def parse_csv_dataset(csv_text: str) -> dict[str, Any]:
    """Parse a CSV string of historical YouTube snapshots and validate it."""
    reader = csv.DictReader(io.StringIO(csv_text))
    return parse_and_validate_dataset(list(reader))


def generate_synthetic_benchmark_dataset(
    *,
    seed: int = 42,
    n_records: int = 120,
) -> dict[str, Any]:
    """Generate a CLEARLY LABELLED synthetic historical YouTube dataset (`is_synthetic=True`)
    for verifying and demonstrating the walk-forward backtesting engine when real archived
    snapshots have not yet been imported.
    """
    rng = random.Random(seed)  # noqa: S311
    niche_specs = [
        ("Engineering Disasters", 32.0, 88.0, 1.45),
        ("Local AI Workflows", 38.0, 92.0, 1.55),
        ("Generic Daily Vlogs", 86.0, 55.0, 0.72),
        ("Maritime History Mysteries", 28.0, 85.0, 1.40),
        ("Saturated Gaming Clips", 92.0, 60.0, 0.68),
        (" Practical Electronics Repair", 42.0, 80.0, 1.25),
    ]
    channels = [
        ("ch_small_01", 6_500, 4_000),
        ("ch_small_02", 14_000, 7_500),
        ("ch_mid_01", 55_000, 22_000),
        ("ch_mid_02", 85_000, 35_000),
        ("ch_large_01", 320_000, 95_000),
        ("ch_large_02", 610_000, 160_000),
    ]

    base_start = datetime(2026, 1, 5, 12, 0, tzinfo=timezone.utc)
    raw_rows: list[dict[str, Any]] = []

    for i in range(n_records):
        niche_name, sat, feas, latent_growth = niche_specs[i % len(niche_specs)]
        ch_id, subs, ch_med = channels[(i * 3 + rng.randint(0, 2)) % len(channels)]

        pred_dt = base_start + timedelta(days=i * 2 + rng.randint(0, 1))
        out_dt = pred_dt + timedelta(days=30)
        age_days = round(rng.choice([2.0, 3.0, 5.0, 14.0, 30.0, 45.0]), 1)

        # Realistic snapshot dynamics: older videos have accumulated higher raw views by t_pred,
        # whereas young high-velocity videos in low-saturation niches compound after t_pred.
        maturity_frac = min(1.0, 0.22 + (age_days / 38.0))
        base_draw = rng.uniform(0.45, 1.85)
        observed_views = max(120, int(ch_med * base_draw * maturity_frac))

        daily_vel_ratio = (observed_views / age_days) / max(1.0, ch_med / 14.0)
        is_fast_young = age_days <= 7.0 and daily_vel_ratio >= 1.35
        small_breakout = subs < 25_000 and is_fast_young
        unsaturated_boost = 1.65 if sat < 45.0 else (0.45 if sat > 80.0 else 0.95)
        noise = rng.uniform(0.72, 1.38)

        if is_fast_young and sat < 45.0:
            growth_mult = rng.uniform(2.4, 4.2) * (1.2 if small_breakout else 1.0) * noise
        else:
            remaining_life = max(0.08, 1.05 - maturity_frac)
            growth_mult = remaining_life * latent_growth * unsaturated_boost * 0.65 * noise

        future_addition = int(observed_views * max(0.05, growth_mult))
        realized_future_views = observed_views + max(40, future_addition)

        clean_niche = niche_name.strip()
        topic_word = rng.choice(["Case Study", "Deep Dive", "Breakdown", "Why It Happened", "Guide"])
        title = f"{clean_niche}: {topic_word} #{i + 1}"

        raw_rows.append(
            {
                "video_id": f"synth_vid_{i + 1:04d}",
                "title": title,
                "niche": clean_niche,
                "channel_id": ch_id,
                "channel_subscribers": subs,
                "prediction_timestamp": pred_dt.isoformat(),
                "video_age_days": age_days,
                "observed_views": observed_views,
                "channel_median_views": ch_med,
                "saturation_estimate": sat,
                "production_feasibility": feas,
                "outcome_timestamp": out_dt.isoformat(),
                "realized_future_views": realized_future_views,
            }
        )

    validated = parse_and_validate_dataset(raw_rows)
    validated["is_synthetic"] = True
    validated["provenance_note"] = (
        f"SYNTHETIC BENCHMARK DATASET (seed={seed}, n={n_records}). Generated strictly to verify "
        "walk-forward anti-leakage backtesting mechanics. Does NOT represent real YouTube channel data."
    )
    return validated


def _score_point_in_time_radar(
    feat: PointInTimeFeatureRow,
    prior_niche_hit_rates: dict[str, float],
) -> float:
    """Compute Opportunity Radar score using ONLY point-in-time features + strictly past priors."""
    early_ratio = feat.observed_views / max(1, feat.channel_median_views)
    vpd = feat.observed_views / max(0.5, feat.video_age_days)
    rel_vpd = vpd / max(1.0, feat.channel_median_views / 14.0)

    ratio_component = min(100.0, (early_ratio / 4.0) * 100.0)
    velocity_component = min(100.0, math.log1p(rel_vpd) * 42.0)

    small_bonus = 0.0
    if feat.channel_subscribers is not None and feat.channel_subscribers < 25_000 and early_ratio >= 1.4:
        small_bonus = 14.0
    elif feat.channel_subscribers is not None and feat.channel_subscribers < 100_000 and early_ratio >= 1.6:
        small_bonus = 7.0

    room_component = 100.0 - feat.saturation_estimate
    rel_component = lexical_overlap_score(feat.niche, feat.title)
    prior_bonus = (prior_niche_hit_rates.get(feat.niche, 0.35) - 0.35) * 35.0

    score = (
        ratio_component * 0.30
        + velocity_component * 0.28
        + room_component * 0.18
        + feat.production_feasibility * 0.10
        + rel_component * 0.06
        + small_bonus
        + prior_bonus
    )
    return round(max(0.0, min(100.0, score)), 4)


def _spearman_corr(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    if n < 3:
        return 0.0

    def _ranks(vals: list[float]) -> list[float]:
        indexed = sorted(enumerate(vals), key=lambda t: t[1])
        out = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
                j += 1
            avg_rank = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                out[indexed[k][0]] = avg_rank
            i = j + 1
        return out

    rx = _ranks(xs)
    ry = _ranks(ys)
    mx, my = mean(rx), mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den_x = math.sqrt(sum((a - mx) ** 2 for a in rx))
    den_y = math.sqrt(sum((b - my) ** 2 for b in ry))
    if den_x == 0 or den_y == 0:
        return 0.0
    return round(num / (den_x * den_y), 4)


def _ndcg_at_k(scores: list[float], relevances: list[float], k: int) -> float:
    if not scores or k <= 0:
        return 0.0
    k_eff = min(k, len(scores))
    paired = sorted(zip(scores, relevances), key=lambda x: x[0], reverse=True)[:k_eff]
    dcg = sum((2 ** (1.0 if rel > 0 else 0.0) - 1.0) / math.log2(idx + 2) for idx, (_, rel) in enumerate(paired))
    ideal = sorted(relevances, reverse=True)[:k_eff]
    idcg = sum((2 ** (1.0 if rel > 0 else 0.0) - 1.0) / math.log2(idx + 2) for idx, rel in enumerate(ideal))
    return round(dcg / idcg, 4) if idcg > 0 else 0.0


def _evaluate_predictions(
    rows: list[HistoricalSnapshotRow],
    scores: list[float],
    *,
    top_k: int,
    outlier_threshold: float,
    pred_score_cutoff: float = 55.0,
) -> dict[str, Any]:
    if not rows:
        return {}

    realized_ratios = [r.realized_future_views / max(1, r.channel_median_views) for r in rows]
    actual_positives = [ratio >= outlier_threshold for ratio in realized_ratios]
    total_pos = sum(1 for p in actual_positives if p)
    total_neg = len(rows) - total_pos

    k_eff = min(top_k, len(rows))
    ranked_indices = sorted(range(len(rows)), key=lambda idx: scores[idx], reverse=True)
    top_indices = ranked_indices[:k_eff]
    hits_at_k = sum(1 for idx in top_indices if actual_positives[idx])

    precision_at_k = round(hits_at_k / k_eff, 4) if k_eff > 0 else 0.0
    recall_at_k = round(hits_at_k / total_pos, 4) if total_pos > 0 else 0.0
    ndcg = _ndcg_at_k(scores, [1.0 if p else 0.0 for p in actual_positives], k_eff)
    spearman = _spearman_corr(scores, realized_ratios)

    # Binary classification at pred_score_cutoff (or median score if baseline isn't 0-100 scaled)
    tp = fp = tn = fn = 0
    for sc, is_pos in zip(scores, actual_positives):
        pred_pos = sc >= pred_score_cutoff
        if pred_pos and is_pos:
            tp += 1
        elif pred_pos and not is_pos:
            fp += 1
        elif not pred_pos and not is_pos:
            tn += 1
        else:
            fn += 1

    accuracy = round((tp + tn) / len(rows), 4)
    fpr = round(fp / total_neg, 4) if total_neg > 0 else 0.0

    return {
        "evaluated_count": len(rows),
        "actual_outlier_count": total_pos,
        "top_k": k_eff,
        "precision_at_k": precision_at_k,
        "recall_at_k": recall_at_k,
        "ndcg_at_k": ndcg,
        "spearman_rank_corr": spearman,
        "outlier_detection_accuracy": accuracy,
        "false_positive_rate": fpr,
    }


def _channel_tier(subs: int | None) -> str:
    if subs is None:
        return "unknown"
    if subs < 25_000:
        return "small_lt_25k"
    if subs <= 100_000:
        return "mid_25k_100k"
    return "large_gt_100k"


def _age_bucket(days: float) -> str:
    if days <= 7.0:
        return "fresh_0_7d"
    if days <= 30.0:
        return "recent_8_30d"
    return "older_31d_plus"


def run_historical_backtest(
    records_raw: list[dict[str, Any]],
    *,
    is_synthetic: bool = False,
    methodology: str = "walk_forward",
    train_fraction: float = 0.6,
    n_folds: int = 4,
    top_k: int = 5,
    outlier_threshold: float = 2.5,
    random_seed: int = 42,
) -> dict[str, Any]:
    """Execute leakage-checked historical backtesting comparing Random, Simple Views/Median,
    and Opportunity Radar across time-split or expanding walk-forward folds.
    """
    validated = parse_and_validate_dataset(records_raw)
    rows = [HistoricalSnapshotRow(**r) for r in validated["records"]]
    if len(rows) < 10:
        raise ValueError(f"At least 10 valid historical snapshot rows are required (got {len(rows)}).")

    # Verify chronological ordering and strict horizon non-leakage
    leakage_checks_passed = validated["rejected_leakage_count"] == 0 and all(
        _parse_iso(r.outcome_timestamp) > _parse_iso(r.prediction_timestamp) for r in rows
    )

    folds: list[tuple[list[HistoricalSnapshotRow], list[HistoricalSnapshotRow]]] = []
    if methodology == "time_split":
        split_idx = max(4, min(len(rows) - 4, int(len(rows) * train_fraction)))
        split_pred_dt = _parse_iso(rows[split_idx].prediction_timestamp)
        strict_train = [r for r in rows[:split_idx] if _parse_iso(r.outcome_timestamp) <= split_pred_dt]
        folds.append((strict_train, rows[split_idx:]))
    else:
        # Walk-forward expanding window
        fold_size = max(4, len(rows) // (n_folds + 1))
        for f_idx in range(1, n_folds + 1):
            start = f_idx * fold_size
            end = len(rows) if f_idx == n_folds else min(len(rows), (f_idx + 1) * fold_size)
            if start >= len(rows):
                break
            test_slice = rows[start:end]
            if not test_slice:
                continue
            fold_pred_start = _parse_iso(test_slice[0].prediction_timestamp)
            strict_train = [
                r for r in rows[:start] if _parse_iso(r.outcome_timestamp) <= fold_pred_start
            ]
            folds.append((strict_train, test_slice))

    rng = random.Random(random_seed)  # noqa: S311
    all_test_rows: list[HistoricalSnapshotRow] = []
    radar_scores_all: list[float] = []
    simple_scores_all: list[float] = []
    random_scores_all: list[float] = []
    fold_precisions: list[float] = []
    fold_summaries: list[dict[str, Any]] = []

    for fold_num, (train_rows, test_rows) in enumerate(folds, start=1):
        # Compute prior niche hit rates strictly from completed past outcomes
        niche_totals: dict[str, list[bool]] = {}
        for tr in train_rows:
            is_hit = (tr.realized_future_views / max(1, tr.channel_median_views)) >= outlier_threshold
            niche_totals.setdefault(tr.niche, []).append(is_hit)
        priors = {k: sum(v) / len(v) for k, v in niche_totals.items() if v}

        fold_radar: list[float] = []
        fold_simple: list[float] = []
        fold_rand: list[float] = []

        for row in test_rows:
            pit = _to_point_in_time(row)
            assert not hasattr(pit, "realized_future_views"), "Anti-leakage invariant violated"
            fold_radar.append(_score_point_in_time_radar(pit, priors))
            fold_simple.append(round(pit.observed_views / max(1, pit.channel_median_views), 4))
            fold_rand.append(round(rng.uniform(0.0, 100.0), 4))

        fold_eval = _evaluate_predictions(
            test_rows,
            fold_radar,
            top_k=min(top_k, len(test_rows)),
            outlier_threshold=outlier_threshold,
            pred_score_cutoff=52.0,
        )
        fold_precisions.append(fold_eval["precision_at_k"])
        fold_summaries.append(
            {
                "fold": fold_num,
                "strict_past_train_count": len(train_rows),
                "test_count": len(test_rows),
                "test_start": test_rows[0].prediction_timestamp,
                "test_end": test_rows[-1].prediction_timestamp,
                **fold_eval,
            }
        )

        all_test_rows.extend(test_rows)
        radar_scores_all.extend(fold_radar)
        simple_scores_all.extend(fold_simple)
        random_scores_all.extend(fold_rand)

    radar_metrics = _evaluate_predictions(
        all_test_rows,
        radar_scores_all,
        top_k=top_k,
        outlier_threshold=outlier_threshold,
        pred_score_cutoff=52.0,
    )
    simple_cutoff = float(median(simple_scores_all)) if simple_scores_all else 1.5
    simple_metrics = _evaluate_predictions(
        all_test_rows,
        simple_scores_all,
        top_k=top_k,
        outlier_threshold=outlier_threshold,
        pred_score_cutoff=max(outlier_threshold * 0.75, simple_cutoff),
    )
    random_metrics = _evaluate_predictions(
        all_test_rows,
        random_scores_all,
        top_k=top_k,
        outlier_threshold=outlier_threshold,
        pred_score_cutoff=50.0,
    )

    score_std = pstdev(fold_precisions) if len(fold_precisions) >= 2 else 0.0
    score_stability = round(max(0.0, min(100.0, (1.0 - score_std) * 100.0)), 2)

    # Segmented breakdowns: by niche, channel size, and video age
    def _group_breakdown(key_fn) -> dict[str, dict[str, Any]]:
        buckets: dict[str, list[int]] = {}
        for idx, r in enumerate(all_test_rows):
            buckets.setdefault(key_fn(r), []).append(idx)
        out: dict[str, dict[str, Any]] = {}
        for label, idxs in sorted(buckets.items()):
            sub_rows = [all_test_rows[i] for i in idxs]
            sub_scores = [radar_scores_all[i] for i in idxs]
            ev = _evaluate_predictions(
                sub_rows,
                sub_scores,
                top_k=min(3, len(sub_rows)),
                outlier_threshold=outlier_threshold,
                pred_score_cutoff=52.0,
            )
            out[label] = {
                "count": len(sub_rows),
                "mean_radar_score": round(mean(sub_scores), 2),
                "precision_at_3": ev["precision_at_k"],
                "outlier_accuracy": ev["outlier_detection_accuracy"],
            }
        return out

    # Sensitivity analysis across outlier thresholds and K values
    sensitivity: list[dict[str, Any]] = []
    for thresh in (2.0, 2.5, 3.0, 4.0):
        for k_val in (3, 5, 10):
            ev_r = _evaluate_predictions(
                all_test_rows,
                radar_scores_all,
                top_k=k_val,
                outlier_threshold=thresh,
                pred_score_cutoff=52.0,
            )
            ev_s = _evaluate_predictions(
                all_test_rows,
                simple_scores_all,
                top_k=k_val,
                outlier_threshold=thresh,
                pred_score_cutoff=thresh * 0.75,
            )
            sensitivity.append(
                {
                    "outlier_threshold": thresh,
                    "top_k": ev_r["top_k"],
                    "radar_precision_at_k": ev_r["precision_at_k"],
                    "simple_baseline_precision_at_k": ev_s["precision_at_k"],
                    "radar_ndcg_at_k": ev_r["ndcg_at_k"],
                    "actual_outliers": ev_r["actual_outlier_count"],
                }
            )

    metrics_payload = {
        **radar_metrics,
        "score_stability": score_stability,
        "fold_count": len(folds),
        "folds": fold_summaries,
        "by_niche": _group_breakdown(lambda r: r.niche),
        "by_channel_size": _group_breakdown(lambda r: _channel_tier(r.channel_subscribers)),
        "by_video_age": _group_breakdown(lambda r: _age_bucket(r.video_age_days)),
        "disclaimer": (
            "SYNTHETIC BENCHMARK EVALUATION — does not reflect real channel performance."
            if is_synthetic
            else "Historical content-opportunity evaluation — past outlier patterns do not guarantee future views or monetization."
        ),
    }

    baselines_payload = {
        "random_baseline": random_metrics,
        "simple_views_to_median_baseline": simple_metrics,
        "opportunity_radar": radar_metrics,
    }

    return {
        "is_synthetic": is_synthetic,
        "methodology": methodology,
        "leakage_checks_passed": leakage_checks_passed,
        "dataset_summary": {k: v for k, v in validated.items() if k != "records"},
        "metrics": metrics_payload,
        "baselines": baselines_payload,
        "sensitivity": sensitivity,
    }
