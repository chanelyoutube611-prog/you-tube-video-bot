# Opportunity Radar Methodology

`intelligence/niche_discovery.py` implements transparent, evidence-based YouTube niche and topic evaluation without paid APIs or fabricated metrics.

---

## 1. Nine Evaluated Dimensions

1. **Views Relative to Channel Median (`outlier_ratio`):** `observed_views / channel_median_views`. Ratios `>= 2.5x` indicate a breakout audience signal relative to that channel's baseline.
2. **Video Age & Velocity (`views_per_day`):** Accounts for `published_days_ago` so recent fast-moving videos score higher than multi-year accumulations.
3. **Channel Size (`channel_subscribers`):** Identifies small-channel breakouts (`< 25,000` subscribers achieving `>= 2.5x` outlier performance), proving a topic can travel without incumbent subscriber authority.
4. **Topic Relevance (`lexical_overlap_score`):** Token intersection between niche/topic query and observed titles.
5. **Performance Consistency (`consistency_score`):** Evaluates coefficient of variation across multiple observations so single-fluke outliers are distinguished from repeatable niche demand.
6. **Content Saturation (`competition_score`):** Inverse of `estimated_competitor_saturation` (`100 - saturation`).
7. **Number of Competing Channels (`competing_channel_count`):** Counts distinct observed `channel_id` entries.
8. **Originality Potential (`originality_score`):** Blends differentiation headroom with topic alignment.
9. **Production Difficulty / Local Feasibility (`production_fit_score`):** Measures suitability for local zero-cost production on CPU / Intel Iris Xe.

---

## 2. Transparency, Confidence & Caveats

- **Confidence Levels (`high | medium | low`):** Automatically downgraded when fewer than 5 observations are provided or optional fields (`channel_subscribers`, `channel_id`) are omitted.
- **Disclosed Missing Information:** Every omitted metric is listed explicitly in `missing_information` rather than invented.
- **No Profitability Guarantee:** A `2.5x` outlier ratio is strictly a content-discovery signal, **not** proof of channel profitability or guaranteed YouTube monetization.
