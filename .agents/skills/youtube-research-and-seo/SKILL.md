---
name: youtube-research-and-seo
description: Run evidence-based YouTube niche discovery, chronological anti-leakage backtesting, provenance claim verification, and compliant SEO packaging in AI Video Studio.
---

# YouTube Research, Backtesting & SEO Skill

Use this skill when discovering niches, importing historical YouTube datasets, running Opportunity Radar backtests, verifying script claims, or preparing YouTube SEO packages.

## 1. Evidence-Based Niche Discovery (`intelligence/niche_discovery.py`)

- Treat a `>= 2.5x` views-to-channel-median ratio strictly as an **outlier discovery signal**, never as proof of monetization or guaranteed views.
- Always record missing fields (`channel_subscribers`, `ctr_pct`, `avg_percentage_viewed`) so `confidence_level` reflects actual data completeness.
- When authorized YouTube Data API v3 credentials exist (`D:\ai-video-studio-data\config\youtube_client_secret.json`), batch `videos.list` calls up to **50 video IDs per request** (1 quota unit) and cache results in SQLite.

## 2. Anti-Leakage Historical Backtesting (`intelligence/backtesting.py`)

- Every historical record must satisfy `outcome_timestamp > prediction_timestamp`.
- Channel median priors at prediction time $t$ must be computed **only** from snapshots whose `outcome_timestamp <= fold_pred_start`.
- Always compare `opportunity_radar` against `random_baseline` and `simple_views_to_median_baseline`.
- Never label or present synthetic benchmark runs (`is_synthetic=True`) as real-world YouTube accuracy.

## 3. Provenance & Compliant SEO Packaging (`publishing/`)

- Every `supported` factual claim in `claim_verifications` must reference at least one `verified` `SourceRecord`.
- Enforce YouTube limits: title `<= 100` chars (aim `50-70` chars for mobile visibility), description `<= 5000` chars with `00:00` chapter timestamps, total tag characters `<= 500`, and accurate `contains_synthetic_media` disclosure.
- **Mandatory Human Gate:** Never bypass `PublishApprovalGate` (`ALLOW_AUTO_PUBLISH=false`).
