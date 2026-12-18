import { FormEvent, useState } from "react";
import { apiPatch, apiPost, apiUpload, mediaStreamUrl } from "../api";
import { BudgetGauge, HorizontalBarChart } from "../components/Charts";
import { PageId, WORKFLOW_STAGES } from "../navigation";

/* eslint-disable @typescript-eslint/no-explicit-any */

export function OverviewPage({
  overview,
  projects,
  activeProjectId,
  onSelectProject,
  onNavigate,
  onRefresh,
  notify,
}: {
  overview: any;
  projects: any[];
  activeProjectId: number | null;
  onSelectProject: (id: number) => void;
  onNavigate: (p: PageId) => void;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [name, setName] = useState("");
  const [niche, setNiche] = useState("undecided");
  const [targetFormat, setTargetFormat] = useState("both");
  const counts = overview?.counts ?? {};
  const budget = overview?.budget ?? { estimated_units_consumed: 0, monthly_unit_budget: 200, warning_threshold_pct: 80 };

  const activeProject = projects.find((p) => p.id === activeProjectId) ?? projects[0] ?? null;

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    try {
      const created = await apiPost<any>("/projects", {
        name: name.trim(),
        niche: niche.trim() || "undecided",
        target_format: targetFormat,
      });
      setName("");
      onSelectProject(created.id);
      await onRefresh();
      notify(`Created project "${created.name}".`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create project", true);
    }
  }

  async function handleAdvanceStage(stage: string) {
    if (!activeProject) return;
    try {
      await apiPatch(`/projects/${activeProject.id}`, { workflow_stage: stage });
      await onRefresh();
      notify(`Project stage updated to "${stage}".`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Stage update failed", true);
    }
  }

  return (
    <>
      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-label">Projects</div>
          <div className="stat-value">{counts.projects ?? 0}</div>
          <div className="stat-sub">Standalone studio initiatives</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Scored Niches / Topics</div>
          <div className="stat-value">
            {counts.niches ?? 0} / {counts.topics ?? 0}
          </div>
          <div className="stat-sub">Opportunity Radar records</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Sources / Verified Claims</div>
          <div className="stat-value">
            {counts.sources ?? 0} / {counts.claims ?? 0}
          </div>
          <div className="stat-sub">Provenance ledger</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Scripts / Narrations</div>
          <div className="stat-value">
            {counts.scripts ?? 0} / {counts.narrations ?? 0}
          </div>
          <div className="stat-sub">Pre-production assets</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Rendered Videos / Shorts</div>
          <div className="stat-value">
            {counts.rendered_videos ?? 0} / {counts.shorts ?? 0}
          </div>
          <div className="stat-sub">FFmpeg verified outputs</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Thumbnails / Packages</div>
          <div className="stat-value">
            {counts.thumbnails ?? 0} / {counts.publish_packages ?? 0}
          </div>
          <div className="stat-sub">{counts.approved_packages ?? 0} human-approved</div>
        </div>
      </div>

      <div className="card">
        <h2>
          <span>16-Stage Production Pipeline</span>
          {activeProject && (
            <span className="badge cyan">
              Active: {activeProject.name} · Stage: {activeProject.workflow_stage}
            </span>
          )}
        </h2>
        <div className="pipeline-strip">
          {WORKFLOW_STAGES.map((st) => {
            const slug = st.toLowerCase().replace(/\s+/g, "_");
            const active = activeProject?.workflow_stage === slug;
            return (
              <button
                type="button"
                key={st}
                className={`stage-pill ${active ? "done" : ""}`}
                onClick={() => void handleAdvanceStage(slug)}
                title="Click to mark active project at this workflow stage"
              >
                {st}
              </button>
            );
          })}
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12 }}>
          <button type="button" className="secondary" onClick={() => onNavigate("radar")}>
            1. Discover Niches
          </button>
          <button type="button" className="secondary" onClick={() => onNavigate("research")}>
            2. Collect Sources
          </button>
          <button type="button" className="secondary" onClick={() => onNavigate("scripts")}>
            3. Draft Script
          </button>
          <button type="button" className="secondary" onClick={() => onNavigate("narration")}>
            4. Synthesize Narration
          </button>
          <button type="button" className="secondary" onClick={() => onNavigate("production")}>
            5. Render Timeline
          </button>
          <button type="button" className="secondary" onClick={() => onNavigate("publishing")}>
            6. Human Publish Gate
          </button>
        </div>
      </div>

      <div className="grid-2">
        <section className="card">
          <h2>Create or Select Studio Project</h2>
          <form onSubmit={handleCreate}>
            <input
              type="text"
              placeholder="Project title (e.g. Engineering Case Study Ep. 1)"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <div className="row">
              <input
                type="text"
                placeholder="Initial niche (or undecided)"
                value={niche}
                onChange={(e) => setNiche(e.target.value)}
              />
              <select value={targetFormat} onChange={(e) => setTargetFormat(e.target.value)}>
                <option value="both">Both (16:9 + 9:16 Shorts)</option>
                <option value="long_form">Long-form (16:9)</option>
                <option value="shorts">YouTube Shorts (9:16)</option>
              </select>
            </div>
            <button type="submit">Create Project</button>
          </form>
          <ul className="list">
            {projects.length === 0 ? (
              <li className="muted">No projects created yet.</li>
            ) : (
              projects.map((p) => (
                <li
                  key={p.id}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    borderColor: p.id === activeProject?.id ? "#38bdf8" : undefined,
                  }}
                >
                  <div>
                    <strong>#{p.id} {p.name}</strong> · {p.niche} ({p.target_format})
                    <div className="muted">Stage: {p.workflow_stage}</div>
                  </div>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => onSelectProject(p.id)}
                  >
                    {p.id === activeProject?.id ? "Selected" : "Select"}
                  </button>
                </li>
              ))
            )}
          </ul>
        </section>

        <section className="card">
          <h2>Resource &amp; Output Snapshot</h2>
          <BudgetGauge
            used={Number(budget.estimated_units_consumed ?? 0)}
            budget={Number(budget.monthly_unit_budget ?? 200)}
            warnPct={Number(budget.warning_threshold_pct ?? 80)}
          />
          <HorizontalBarChart
            items={[
              { label: "Scored Niches", value: counts.niches ?? 0, max: 20 },
              { label: "Verified Sources", value: counts.sources ?? 0, max: 20 },
              { label: "Scripts Drafted", value: counts.scripts ?? 0, max: 10 },
              { label: "Rendered Videos & Shorts", value: (counts.rendered_videos ?? 0) + (counts.shorts ?? 0), max: 10, color: "#22c55e" },
              { label: "Backtest Runs", value: counts.backtest_runs ?? 0, max: 10, color: "#f59e0b" },
            ]}
          />
        </section>
      </div>
    </>
  );
}

export function OpportunityRadarPage({
  niches,
  topics,
  activeProjectId,
  onRefresh,
  notify,
}: {
  niches: any[];
  topics: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [name, setName] = useState("");
  const [category, setCategory] = useState("documentary");
  const [saturation, setSaturation] = useState("38");
  const [feasibility, setFeasibility] = useState("85");
  const [originality, setOriginality] = useState("78");

  const [obsTitle, setObsTitle] = useState("");
  const [obsViews, setObsViews] = useState("140000");
  const [obsMedian, setObsMedian] = useState("32000");
  const [obsAge, setObsAge] = useState("12");
  const [obsSubs, setObsSubs] = useState("18500");
  const [obsChannel, setObsChannel] = useState("ch_alpha");

  const [topicTitle, setTopicTitle] = useState("");
  const [topicHook, setTopicHook] = useState("");
  const [selectedNicheId, setSelectedNicheId] = useState<string>("");

  async function handleScoreNiche(e: FormEvent) {
    e.preventDefault();
    if (!name.trim() || !obsTitle.trim()) return;
    try {
      const evaluated = await apiPost<any>("/niches/evaluate", {
        name: name.trim(),
        category: category.trim() || "general",
        estimated_competitor_saturation: Number(saturation),
        local_production_feasibility: Number(feasibility),
        originality_potential: Number(originality),
        observations: [
          {
            title: obsTitle.trim(),
            views: Number(obsViews) || 0,
            channel_median_views: Math.max(1, Number(obsMedian) || 1),
            published_days_ago: Math.max(1, Number(obsAge) || 14),
            channel_id: obsChannel.trim(),
            channel_subscribers: obsSubs.trim() ? Number(obsSubs) : null,
          },
        ],
      });
      setName("");
      setObsTitle("");
      await onRefresh();
      notify(`Scored niche "${evaluated.name}" at ${evaluated.total_score}/100 (${evaluated.confidence_level} confidence).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Niche evaluation failed", true);
    }
  }

  async function handleAddTopic(e: FormEvent) {
    e.preventDefault();
    if (!topicTitle.trim()) return;
    try {
      const t = await apiPost<any>("/topics", {
        niche_id: selectedNicheId ? Number(selectedNicheId) : niches[0]?.id ?? null,
        title: topicTitle.trim(),
        hook_angle: topicHook.trim(),
        outlier_ratio: 3.1,
        keyword_overlap_score: 72.0,
      });
      if (activeProjectId) {
        await apiPatch(`/projects/${activeProjectId}`, {
          selected_topic_id: t.id,
          selected_niche_id: t.niche_id,
          workflow_stage: "topic_selection",
        });
      }
      setTopicTitle("");
      setTopicHook("");
      await onRefresh();
      notify(`Saved topic "${t.title}".`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Topic creation failed", true);
    }
  }

  const topNiche = niches[0] ?? null;

  return (
    <>
      <div className="alert">
        <strong>Discovery Signal Disclaimer:</strong> A ≥2.5x views-to-channel-median outlier ratio is an
        evidence signal of viewer interest—not proof of profitability or guaranteed monetization.
      </div>

      <div className="grid-2">
        <section className="card">
          <h2>9-Factor Niche Opportunity Evaluator (0 AI Units)</h2>
          <form onSubmit={handleScoreNiche}>
            <div className="row">
              <label>
                Candidate Niche
                <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Industrial Engineering Case Studies" />
              </label>
              <label>
                Category
                <input value={category} onChange={(e) => setCategory(e.target.value)} />
              </label>
            </div>
            <div className="row">
              <label>
                Saturation (0–100)
                <input type="number" min="0" max="100" value={saturation} onChange={(e) => setSaturation(e.target.value)} />
              </label>
              <label>
                Local Feasibility (0–100)
                <input type="number" min="0" max="100" value={feasibility} onChange={(e) => setFeasibility(e.target.value)} />
              </label>
              <label>
                Originality (0–100)
                <input type="number" min="0" max="100" value={originality} onChange={(e) => setOriginality(e.target.value)} />
              </label>
            </div>
            <h3>Observed Competitor / Reference Video Evidence</h3>
            <input
              placeholder="Observed video title"
              value={obsTitle}
              onChange={(e) => setObsTitle(e.target.value)}
            />
            <div className="row">
              <label>
                Observed Views
                <input type="number" value={obsViews} onChange={(e) => setObsViews(e.target.value)} />
              </label>
              <label>
                Channel Median Views
                <input type="number" value={obsMedian} onChange={(e) => setObsMedian(e.target.value)} />
              </label>
              <label>
                Video Age (Days)
                <input type="number" value={obsAge} onChange={(e) => setObsAge(e.target.value)} />
              </label>
            </div>
            <div className="row">
              <label>
                Channel Subscribers
                <input type="number" value={obsSubs} onChange={(e) => setObsSubs(e.target.value)} />
              </label>
              <label>
                Channel Identifier
                <input value={obsChannel} onChange={(e) => setObsChannel(e.target.value)} />
              </label>
            </div>
            <button type="submit">Evaluate &amp; Store Niche Evidence</button>
          </form>
        </section>

        <section className="card">
          <h2>Top Niche Factor Breakdown</h2>
          {topNiche ? (
            <>
              <p>
                <strong>{topNiche.name}</strong> ({topNiche.category}) — Composite:{" "}
                <strong style={{ color: "#38bdf8" }}>{topNiche.total_score}/100</strong> ·{" "}
                <span className="badge cyan">Confidence: {topNiche.confidence_level}</span>
              </p>
              <HorizontalBarChart
                items={[
                  { label: "Outlier Signal", value: topNiche.outlier_score, suffix: "/100" },
                  { label: "Demand & Velocity", value: topNiche.demand_score, suffix: "/100" },
                  { label: "Competition Headroom", value: topNiche.competition_score, suffix: "/100", color: "#22c55e" },
                  { label: "Consistency", value: topNiche.consistency_score, suffix: "/100" },
                  { label: "Originality Potential", value: topNiche.originality_score, suffix: "/100" },
                  { label: "Local Production Fit", value: topNiche.production_fit_score, suffix: "/100", color: "#22c55e" },
                ]}
              />
              {(() => {
                const missing: string[] = JSON.parse(topNiche.missing_info_json || "[]");
                return missing.length > 0 ? (
                  <>
                    <h3>Disclosed Missing Information</h3>
                    <ul className="list">
                      {missing.map((m, i) => (
                        <li key={i} className="muted">{m}</li>
                      ))}
                    </ul>
                  </>
                ) : null;
              })()}
            </>
          ) : (
            <p className="muted">Evaluate a candidate niche to inspect its 9-factor breakdown.</p>
          )}
        </section>
      </div>

      <div className="grid-2">
        <section className="card">
          <h2>Ranked Niche Leaderboard ({niches.length})</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Niche</th>
                  <th>Total</th>
                  <th>Outlier</th>
                  <th>Demand</th>
                  <th>Room</th>
                  <th>Confidence</th>
                </tr>
              </thead>
              <tbody>
                {niches.length === 0 ? (
                  <tr><td colSpan={6} className="muted">No niches evaluated yet.</td></tr>
                ) : (
                  niches.map((n) => (
                    <tr key={n.id}>
                      <td><strong>{n.name}</strong><div className="muted">{n.category}</div></td>
                      <td><strong>{n.total_score}</strong></td>
                      <td>{n.outlier_score}</td>
                      <td>{n.demand_score}</td>
                      <td>{n.competition_score}</td>
                      <td>{n.confidence_level}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card">
          <h2>Topic Discovery &amp; Selection ({topics.length})</h2>
          <form onSubmit={handleAddTopic}>
            <select value={selectedNicheId} onChange={(e) => setSelectedNicheId(e.target.value)}>
              <option value="">Link to niche (defaults to top niche)</option>
              {niches.map((n) => (
                <option key={n.id} value={n.id}>{n.name} ({n.total_score})</option>
              ))}
            </select>
            <input
              placeholder="Original video topic title"
              value={topicTitle}
              onChange={(e) => setTopicTitle(e.target.value)}
            />
            <input
              placeholder="Opening hook angle"
              value={topicHook}
              onChange={(e) => setTopicHook(e.target.value)}
            />
            <button type="submit">Save Topic &amp; Link to Project</button>
          </form>
          <ul className="list">
            {topics.map((t) => (
              <li key={t.id}>
                <strong>{t.title}</strong> · Outlier {t.outlier_ratio}x
                {t.hook_angle && <div className="muted">Hook: {t.hook_angle}</div>}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}

export function BacktestingPage({
  datasets,
  runs,
  onRefresh,
  notify,
}: {
  datasets: any[];
  runs: any[];
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [methodology, setMethodology] = useState<"walk_forward" | "time_split">("walk_forward");
  const [topK, setTopK] = useState("5");
  const [threshold, setThreshold] = useState("2.5");
  const [selectedDsId, setSelectedDsId] = useState("");
  const [csvText, setCsvText] = useState("");
  const [importName, setImportName] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleGenerateSynthetic() {
    setBusy(true);
    try {
      const ds = await apiPost<any>("/backtests/datasets/synthetic", {
        name: "Synthetic Historical YouTube Benchmark (120 Snapshots, Seed 42)",
        seed: 42,
        n_records: 120,
      });
      setSelectedDsId(String(ds.id));
      await onRefresh();
      notify(`Created clearly-labeled synthetic dataset #${ds.id} (${ds.valid_record_count} snapshots).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to generate synthetic dataset", true);
    } finally {
      setBusy(false);
    }
  }

  async function handleImportCsv(e: FormEvent) {
    e.preventDefault();
    if (!csvText.trim() || !importName.trim()) return;
    try {
      const ds = await apiPost<any>("/backtests/datasets/import", {
        name: importName.trim(),
        format: "csv",
        csv_text: csvText,
        is_synthetic: false,
        provenance_note: "User-imported historical CSV snapshot dataset",
      });
      setCsvText("");
      setImportName("");
      setSelectedDsId(String(ds.id));
      await onRefresh();
      notify(`Imported historical dataset "${ds.name}" (${ds.valid_record_count} valid rows).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "CSV import failed", true);
    }
  }

  async function handleRunBacktest(e: FormEvent) {
    e.preventDefault();
    const dsId = selectedDsId ? Number(selectedDsId) : datasets[0]?.id;
    if (!dsId) {
      notify("Create or import a dataset first.", true);
      return;
    }
    setBusy(true);
    try {
      const run = await apiPost<any>("/backtests/run", {
        dataset_id: dsId,
        name: `${methodology === "walk_forward" ? "Walk-Forward" : "Time-Split"} Evaluation (K=${topK}, >=${threshold}x)`,
        methodology,
        top_k: Number(topK) || 5,
        outlier_threshold: Number(threshold) || 2.5,
      });
      await onRefresh();
      notify(`Backtest run #${run.id} complete (anti-leakage verified=${run.leakage_checks_passed}).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Backtest failed", true);
    } finally {
      setBusy(false);
    }
  }

  const latestRun = runs[0] ?? null;
  const latestMetrics = latestRun ? JSON.parse(latestRun.metrics_json || "{}") : null;
  const latestBaselines = latestRun ? JSON.parse(latestRun.baselines_json || "{}") : null;
  const latestSensitivity: any[] = latestRun ? JSON.parse(latestRun.sensitivity_json || "[]") : [];

  return (
    <>
      <div className="alert">
        <strong>Historical Content-Opportunity Backtesting (Not Financial Trading):</strong> Predictions use
        strictly point-in-time snapshot features (`prediction_timestamp &lt; outcome_timestamp`). Past outlier
        accuracy never guarantees future video success or monetization.
      </div>

      <div className="grid-2">
        <section className="card">
          <h2>1. Historical Snapshot Datasets ({datasets.length})</h2>
          <button type="button" disabled={busy} onClick={() => void handleGenerateSynthetic()}>
            Generate Labelled Synthetic Benchmark Dataset (120 Snapshots)
          </button>
          <h3>Or Import Real Historical CSV Snapshots</h3>
          <form onSubmit={handleImportCsv}>
            <input
              placeholder="Dataset name (e.g. Q3 Collected Niche Snapshots)"
              value={importName}
              onChange={(e) => setImportName(e.target.value)}
            />
            <textarea
              placeholder="video_id,title,niche,channel_id,channel_subscribers,prediction_timestamp,video_age_days,observed_views,channel_median_views,outcome_timestamp,realized_future_views"
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
            />
            <button type="submit" className="secondary">Validate &amp; Import CSV</button>
          </form>
          <ul className="list">
            {datasets.map((d) => (
              <li key={d.id}>
                <strong>#{d.id} {d.name}</strong>{" "}
                <span className={`badge ${d.is_synthetic ? "warn" : "ok"}`}>
                  {d.is_synthetic ? "SYNTHETIC TEST DATA" : "REAL IMPORTED DATA"}
                </span>
                <div className="muted">
                  Valid: {d.valid_record_count} · Deduped: {d.duplicate_count} · Window:{" "}
                  {d.earliest_timestamp.slice(0, 10)} → {d.latest_timestamp.slice(0, 10)}
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section className="card">
          <h2>2. Run Anti-Leakage Evaluation</h2>
          <form onSubmit={handleRunBacktest}>
            <label>
              Dataset
              <select value={selectedDsId} onChange={(e) => setSelectedDsId(e.target.value)}>
                <option value="">Latest available dataset</option>
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    #{d.id} {d.name} ({d.is_synthetic ? "SYNTHETIC" : "REAL"})
                  </option>
                ))}
              </select>
            </label>
            <div className="row">
              <label>
                Methodology
                <select value={methodology} onChange={(e) => setMethodology(e.target.value as any)}>
                  <option value="walk_forward">Expanding Walk-Forward (4 Folds)</option>
                  <option value="time_split">Chronological Time Split (60/40)</option>
                </select>
              </label>
              <label>
                Top-K
                <input type="number" min="1" max="25" value={topK} onChange={(e) => setTopK(e.target.value)} />
              </label>
              <label>
                Outlier Threshold (x)
                <input type="number" step="0.5" min="1.5" value={threshold} onChange={(e) => setThreshold(e.target.value)} />
              </label>
            </div>
            <button type="submit" disabled={busy}>Execute Backtest &amp; Baseline Comparison</button>
          </form>

          {latestRun && latestBaselines && latestMetrics && (
            <div style={{ marginTop: 16 }}>
              <div className="badges" style={{ marginBottom: 10 }}>
                <span className={`badge ${latestRun.is_synthetic ? "warn" : "ok"}`}>
                  {latestRun.is_synthetic ? "SYNTHETIC BENCHMARK RESULT" : "REAL HISTORICAL RESULT"}
                </span>
                <span className="badge ok">
                  Leakage Checks: {latestRun.leakage_checks_passed ? "PASSED" : "FAILED"}
                </span>
                <span className="badge cyan">
                  Stability: {latestMetrics.score_stability}/100
                </span>
              </div>
              <h3>Precision@{latestMetrics.top_k} Comparison (Model vs Baselines)</h3>
              <HorizontalBarChart
                items={[
                  {
                    label: "Opportunity Radar (Multi-Factor)",
                    value: (latestBaselines.opportunity_radar?.precision_at_k ?? 0) * 100,
                    suffix: "%",
                    color: "#38bdf8",
                  },
                  {
                    label: "Simple Views / Channel Median Baseline",
                    value: (latestBaselines.simple_views_to_median_baseline?.precision_at_k ?? 0) * 100,
                    suffix: "%",
                    color: "#f59e0b",
                  },
                  {
                    label: "Random Baseline (Seeded)",
                    value: (latestBaselines.random_baseline?.precision_at_k ?? 0) * 100,
                    suffix: "%",
                    color: "#94a3b8",
                  },
                ]}
              />
            </div>
          )}
        </section>
      </div>

      {latestRun && latestMetrics && latestBaselines && (
        <div className="grid-2">
          <section className="card">
            <h2>3. Detailed Model vs. Baseline Metrics</h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>Precision@K</th>
                    <th>Recall@K</th>
                    <th>NDCG@K</th>
                    <th>Spearman</th>
                    <th>Accuracy</th>
                    <th>FPR</th>
                  </tr>
                </thead>
                <tbody>
                  {[
                    ["Opportunity Radar", latestBaselines.opportunity_radar],
                    ["Simple Views/Median", latestBaselines.simple_views_to_median_baseline],
                    ["Random Baseline", latestBaselines.random_baseline],
                  ].map(([label, m]: any) => (
                    <tr key={label}>
                      <td><strong>{label}</strong></td>
                      <td>{((m?.precision_at_k ?? 0) * 100).toFixed(1)}%</td>
                      <td>{((m?.recall_at_k ?? 0) * 100).toFixed(1)}%</td>
                      <td>{(m?.ndcg_at_k ?? 0).toFixed(3)}</td>
                      <td>{(m?.spearman_rank_corr ?? 0).toFixed(3)}</td>
                      <td>{((m?.outlier_detection_accuracy ?? 0) * 100).toFixed(1)}%</td>
                      <td>{((m?.false_positive_rate ?? 0) * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h3>Performance by Channel Size &amp; Video Age</h3>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Segment</th>
                    <th>Samples</th>
                    <th>Mean Score</th>
                    <th>Precision@3</th>
                    <th>Accuracy</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries({
                    ...(latestMetrics.by_channel_size ?? {}),
                    ...(latestMetrics.by_video_age ?? {}),
                  }).map(([seg, st]: any) => (
                    <tr key={seg}>
                      <td>{seg}</td>
                      <td>{st.count}</td>
                      <td>{st.mean_radar_score}</td>
                      <td>{(st.precision_at_3 * 100).toFixed(1)}%</td>
                      <td>{(st.outlier_accuracy * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card">
            <h2>4. Threshold &amp; Top-K Sensitivity Analysis</h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Threshold</th>
                    <th>Top-K</th>
                    <th>Outliers</th>
                    <th>Radar P@K</th>
                    <th>Simple P@K</th>
                    <th>Radar NDCG</th>
                  </tr>
                </thead>
                <tbody>
                  {latestSensitivity.map((s, idx) => (
                    <tr key={idx}>
                      <td>≥{s.outlier_threshold}x</td>
                      <td>K={s.top_k}</td>
                      <td>{s.actual_outliers}</td>
                      <td><strong>{(s.radar_precision_at_k * 100).toFixed(1)}%</strong></td>
                      <td>{(s.simple_baseline_precision_at_k * 100).toFixed(1)}%</td>
                      <td>{s.radar_ndcg_at_k}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </>
  );
}

export function ResearchWorkspacePage({
  sources,
  claims,
  activeProjectId,
  onRefresh,
  notify,
}: {
  sources: any[];
  claims: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [sourceType, setSourceType] = useState("official");
  const [credibility, setCredibility] = useState("90");
  const [summary, setSummary] = useState("");
  const [status, setStatus] = useState("verified");

  const [claimText, setClaimText] = useState("");
  const [claimStatus, setClaimStatus] = useState("supported");
  const [selectedSourceId, setSelectedSourceId] = useState("");
  const [reviewerNote, setReviewerNote] = useState("");

  async function handleAddSource(e: FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    try {
      await apiPost("/provenance/sources", {
        project_id: activeProjectId,
        title: title.trim(),
        url: url.trim(),
        source_type: sourceType,
        credibility_score: Number(credibility) || 80,
        summary: summary.trim(),
        status,
      });
      setTitle("");
      setUrl("");
      setSummary("");
      await onRefresh();
      notify("Recorded research source in provenance ledger.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to add source", true);
    }
  }

  async function handleAddClaim(e: FormEvent) {
    e.preventDefault();
    if (!claimText.trim()) return;
    try {
      const sid = selectedSourceId ? [Number(selectedSourceId)] : sources[0]?.id ? [sources[0].id] : [];
      await apiPost("/provenance/claims", {
        project_id: activeProjectId,
        claim_text: claimText.trim(),
        status: claimStatus,
        source_ids: sid,
        reviewer_note: reviewerNote.trim(),
      });
      setClaimText("");
      setReviewerNote("");
      await onRefresh();
      notify("Verified claim stored in provenance ledger.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Claim verification failed", true);
    }
  }

  return (
    <div className="grid-2">
      <section className="card">
        <h2>Source Collection &amp; Citations ({sources.length})</h2>
        <form onSubmit={handleAddSource}>
          <input placeholder="Primary source title" value={title} onChange={(e) => setTitle(e.target.value)} />
          <input placeholder="https://... official URL or citation reference" value={url} onChange={(e) => setUrl(e.target.value)} />
          <div className="row">
            <select value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
              <option value="official">Official Report / Spec</option>
              <option value="dataset">Empirical Dataset</option>
              <option value="article">Technical Article</option>
              <option value="video">Reference Video</option>
            </select>
            <select value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="verified">Verified</option>
              <option value="pending">Pending Review</option>
              <option value="rejected">Rejected</option>
            </select>
            <input
              type="number"
              min="0"
              max="100"
              value={credibility}
              onChange={(e) => setCredibility(e.target.value)}
              title="Credibility score (0-100)"
            />
          </div>
          <textarea
            placeholder="Key factual findings & summary..."
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
          />
          <button type="submit">Save Source &amp; Citation Key</button>
        </form>
        <ul className="list">
          {sources.map((s) => (
            <li key={s.id}>
              <strong>[{s.citation_key || `SRC-${s.id}`}] {s.title}</strong> ·{" "}
              <span className={`badge ${s.status === "verified" ? "ok" : "warn"}`}>{s.status}</span> ·
              Credibility {s.credibility_score}/100
              {s.summary && <div className="muted">{s.summary}</div>}
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>Claim Extraction &amp; Fact Verification ({claims.length})</h2>
        <form onSubmit={handleAddClaim}>
          <textarea
            placeholder="Factual claim to verify before scripting..."
            value={claimText}
            onChange={(e) => setClaimText(e.target.value)}
          />
          <div className="row">
            <select value={claimStatus} onChange={(e) => setClaimStatus(e.target.value)}>
              <option value="supported">Supported (Requires Verified Source)</option>
              <option value="pending">Pending Check</option>
              <option value="waived">Waived Opinion (Requires Note)</option>
              <option value="unsupported">Unsupported (Flagged)</option>
            </select>
            <select value={selectedSourceId} onChange={(e) => setSelectedSourceId(e.target.value)}>
              <option value="">Link verified source</option>
              {sources.map((s) => (
                <option key={s.id} value={s.id}>
                  #{s.id} {s.title} ({s.status})
                </option>
              ))}
            </select>
          </div>
          <input
            placeholder="Reviewer verification note"
            value={reviewerNote}
            onChange={(e) => setReviewerNote(e.target.value)}
          />
          <button type="submit">Record Claim Verification</button>
        </form>
        <ul className="list">
          {claims.map((c) => (
            <li key={c.id}>
              <span className={`badge ${c.status === "supported" ? "ok" : "warn"}`}>{c.status}</span>{" "}
              {c.claim_text}
              <div className="muted">Linked sources: {c.source_ids_json} {c.reviewer_note && `· ${c.reviewer_note}`}</div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

export function ReferenceAnalyzerPage({
  references,
  activeProjectId,
  onRefresh,
  notify,
}: {
  references: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [urlInput, setUrlInput] = useState("");
  const [accessReport, setAccessReport] = useState<any>(null);
  const [localPath, setLocalPath] = useState("");
  const [mode, setMode] = useState("both");
  const [busy, setBusy] = useState(false);

  async function handleInspectUrl(e: FormEvent) {
    e.preventDefault();
    if (!urlInput.trim()) return;
    try {
      const res = await apiPost("/reference/inspect", { source: urlInput.trim() });
      setAccessReport(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "URL inspection failed", true);
    }
  }

  async function handleFileUpload(file: File | null) {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    setBusy(true);
    try {
      const up = await apiUpload<{ file_path: string }>("/references/upload", fd);
      setLocalPath(up.file_path);
      notify(`Uploaded reference video to private storage: ${up.file_path}`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Upload failed", true);
    } finally {
      setBusy(false);
    }
  }

  async function handleAnalyzeLocal(e: FormEvent) {
    e.preventDefault();
    if (!localPath.trim()) return;
    setBusy(true);
    try {
      await apiPost("/references/analyze-local", {
        file_path: localPath.trim(),
        project_id: activeProjectId,
        mode,
        enable_whisper: false,
      });
      await onRefresh();
      notify("Completed local scene, pacing, contact-sheet, recipe, and blueprint analysis.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Local reference analysis failed", true);
    } finally {
      setBusy(false);
    }
  }

  const latest = references[0] ?? null;

  return (
    <>
      <div className="grid-2">
        <section className="card">
          <h2>Platform URL Access Assessment</h2>
          <form onSubmit={handleInspectUrl}>
            <input
              type="url"
              placeholder="Paste YouTube, Instagram, or Facebook URL"
              value={urlInput}
              onChange={(e) => setUrlInput(e.target.value)}
            />
            <button type="submit" className="secondary">Check Authorized Access Boundary</button>
          </form>
          {accessReport && (
            <div style={{ marginTop: 12 }}>
              <span className="badge cyan">Platform: {accessReport.platform}</span>{" "}
              <span className="badge ok">Method: {accessReport.access_method}</span>
              <p className="muted">{accessReport.recommended_action}</p>
            </div>
          )}
        </section>

        <section className="card">
          <h2>Analyze Authorized Local Video Reference</h2>
          <label>
            Upload Local Video (Stored in D:\ai-video-studio-data)
            <input
              type="file"
              accept="video/*"
              onChange={(e) => void handleFileUpload(e.target.files?.[0] ?? null)}
            />
          </label>
          <form onSubmit={handleAnalyzeLocal} style={{ marginTop: 10 }}>
            <input
              placeholder="Local file path inside D:\ai-video-studio-data\..."
              value={localPath}
              onChange={(e) => setLocalPath(e.target.value)}
            />
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="both">Both (Quick Summary + Detailed Scene Timeline)</option>
              <option value="quick">Quick Overview</option>
              <option value="detailed">Detailed Scene &amp; Recipe Inspection</option>
            </select>
            <button type="submit" disabled={busy}>
              Run PySceneDetect + Contact Sheet + Recipe Pipeline
            </button>
          </form>
        </section>
      </div>

      {latest && (
        <div className="card">
          <h2>
            <span>Latest Reference Analysis (#{latest.id})</span>
            <span className="badge ok">Confidence: {latest.confidence}</span>
          </h2>
          <div className="grid-2">
            <div>
              {latest.contact_sheet_path && (
                <>
                  <h3>Sampled Frame Contact Sheet</h3>
                  <img
                    className="thumb-preview"
                    src={mediaStreamUrl(latest.contact_sheet_path)}
                    alt="Reference contact sheet"
                  />
                </>
              )}
              <h3>Reusable Editing Recipe</h3>
              <pre className="code-pre">{JSON.stringify(JSON.parse(latest.recipe_json || "{}"), null, 2)}</pre>
            </div>
            <div>
              <h3>Timestamped Markdown Report</h3>
              <pre className="code-pre">{latest.report_markdown || "Report ready."}</pre>
              <h3>Original Production Blueprint</h3>
              <pre className="code-pre">{JSON.stringify(JSON.parse(latest.blueprint_json || "{}"), null, 2)}</pre>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
