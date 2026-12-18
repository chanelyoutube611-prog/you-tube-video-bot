# Opportunity Radar Historical Backtest Report

**Evaluation Scope:** Historical YouTube content-opportunity discovery (strictly content/audience momentum modeling — **not** financial trading).  
**Engine Implementation:** [`intelligence/backtesting.py`](../intelligence/backtesting.py)  
**Interactive UI:** Historical Backtesting Dashboard (Page 16)

---

## 1. Dataset Provenance & Labelling

- **Primary Verification Dataset:** Clearly labelled **Synthetic Benchmark Dataset** (`is_synthetic = True`, `seed = 42`, `N = 120` snapshots across 6 niches, 6 channels spanning `<25k` small, `25k–100k` mid, and `>100k` large subscriber tiers, and chronological timestamps from `2026-01-05` to `2026-08-31`, each paired with a strictly 30-day post-prediction `outcome_timestamp`).
- **Real Historical Import Support:** Users can import real archived YouTube CSV or JSON snapshot datasets via `POST /api/backtests/datasets/import` or the Backtesting Dashboard (`is_synthetic = False`).
- **Provenance Rule:** No real historical data was fabricated. Every dataset, API response, and dashboard badge explicitly distinguishes `SYNTHETIC TEST DATA` from `REAL IMPORTED DATA`.

---

## 2. Anti-Leakage Methodology

1. **Temporal Horizon Validation:** `parse_and_validate_dataset()` rejects any row where `outcome_timestamp <= prediction_timestamp` and deduplicates `(video_id, prediction_timestamp)` pairs.
2. **Structural Feature Isolation:** During scoring, predictors receive only `PointInTimeFeatureRow` instances, which physically omit `realized_future_views` and `outcome_timestamp`.
3. **Strict Past-Horizon Priors:** In both **Expanding Walk-Forward (4 Folds)** and **Chronological Time-Split (60/40)** modes, prior niche hit-rate statistics are computed exclusively from historical training rows whose `outcome_timestamp <= current_test_fold_start_timestamp`—eliminating overlapping-window lookahead leakage.

---

## 3. Executed Benchmark Results (`SYNTHETIC BENCHMARK`, `seed=42`, `N=120`, Threshold `>= 2.5x`, `K=5`)

In the calibrated synthetic benchmark, true `>= 2.5x` 30-day breakout outliers represent **6.25%** of evaluated snapshots (`6 / 96` in Walk-Forward), reflecting realistic breakout rarity where older 30–45 day clips have higher raw cumulative views at `t_pred` while young (`2–5 day`) high-velocity clips in unsaturated niches compound post-prediction.

### A. Walk-Forward Evaluation (4 Expanding Folds, `N = 96` Evaluated)

| Model | Precision@5 | Precision@3 | Recall@5 | NDCG@5 | Spearman Rank Corr | Outlier Accuracy | False Positive Rate |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **1. Random Baseline (Seeded)** | `0.0%` | `0.0%` | `0.0%` | `0.000` | `0.033` | `54.2%` | `46.7%` |
| **2. Simple Views / Channel Median** | `0.0%` | `0.0%` | `0.0%` | `0.000` | `0.522` | `93.8%` | `0.0%` |
| **3. Opportunity Radar (Multi-Factor)** | **`20.0%`** | **`33.3%`** | **`16.7%`** | **`0.214`** | **`0.743`** | **`93.8%`** | **`0.0%`** |

- **Cross-Fold Score Stability:** `91.34 / 100`
- **Key Finding:** Naive cumulative `views / channel_median` achieves moderate global correlation (`0.522`) but over-ranks mature 30–45 day clips at the top of the list (`Precision@5 = 0.0%` for future 30-day `>= 2.5x` breakouts), whereas Opportunity Radar's daily velocity + saturation + small-channel breakout weighting lifts `Precision@3` to `33.3%` (>5× base rate) and `Spearman` to `0.743`.

### B. Chronological Time-Split Evaluation (60% Train / 40% Test, `N = 48` Evaluated)

| Model | Precision@5 | Recall@5 | NDCG@5 | Spearman Rank Corr | Outlier Accuracy | False Positive Rate |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **1. Random Baseline** | `0.0%` | `0.0%` | `0.000` | `-0.094` | `50.0%` | `50.0%` |
| **2. Simple Views / Channel Median** | `0.0%` | `0.0%` | `0.000` | `0.324` | `95.8%` | `0.0%` |
| **3. Opportunity Radar** | **`20.0%`** | **`50.0%`** | **`0.307`** | **`0.843`** | **`95.8%`** | **`0.0%`** |

### C. Threshold & Top-K Sensitivity Excerpt (Walk-Forward)

| Outlier Threshold | Top-K | Actual Outliers | Opportunity Radar P@K | Simple Views/Median P@K | Opportunity Radar NDCG@K |
| :---: | :---: | ---: | ---: | ---: | ---: |
| `>= 2.0x` | `K=3` | 10 | `66.7%` | `66.7%` | `0.765` |
| `>= 2.0x` | `K=5` | 10 | `40.0%` | `40.0%` | `0.553` |
| `>= 2.5x` | `K=3` | 6 | **`33.3%`** | `0.0%` | **`0.296`** |
| `>= 2.5x` | `K=5` | 6 | **`20.0%`** | `0.0%` | **`0.214`** |
| `>= 3.0x` | `K=5` | 1 | `0.0%` | `0.0%` | `0.000` |

---

## 4. Limitations

1. **Synthetic Benchmark vs. Live YouTube Ecosystem:** The numbers above come from the deterministic synthetic benchmark (`seed=42`) and validate anti-leakage mechanics and factor sensitivity—not empirical YouTube market returns. Collect real multi-week YouTube snapshots via Opportunity Radar to evaluate live niche accuracy.
2. **Unobserved Packaging Quality:** Point-in-time view snapshots cannot measure thumbnail CTR, actual audience retention curves, or creator execution quality.
3. **No Monetization Guarantee:** High historical ranking metrics never guarantee future video views, subscriber growth, or YouTube Partner Program monetization.

---

## 5. Reproducible Command

```powershell
cd D:\ai-video-studio
.\.venv\Scripts\python.exe -c "import json; from intelligence.backtesting import generate_synthetic_benchmark_dataset, run_historical_backtest; ds = generate_synthetic_benchmark_dataset(seed=42, n_records=120); res = run_historical_backtest(ds['records'], is_synthetic=True, methodology='walk_forward', n_folds=4, top_k=5, outlier_threshold=2.5); print(json.dumps(res['baselines'], indent=2))"
```
