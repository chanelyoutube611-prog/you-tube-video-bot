import { FormEvent, useEffect, useState } from "react";

interface HealthResponse {
  status: string;
  app: {
    app_name: string;
    app_version: string;
    data_root: string;
    db_path: string;
    models_dir: string;
    whisper_device: string;
    whisper_compute_type: string;
  };
  runtime: {
    python_version: string;
    ffmpeg_available: boolean;
    ffprobe_available: boolean;
    sqlite_connected: boolean;
    project_count: number;
    job_count: number;
    niche_count: number;
    reference_analysis_count: number;
  };
  skill: {
    installed: boolean;
    present_files: string[];
    missing_files: string[];
  };
  ai_provider: { name: string; note: string };
  voice_tts: { provider: string; installed: boolean; note: string };
  governance: {
    additional_monthly_budget_eur: number;
    require_human_publish_approval: boolean;
    allow_auto_publish: boolean;
  };
}

interface DoctorResponse {
  overall_ok: boolean;
  checks: { ok: boolean | null; label: string; detail: string }[];
}

interface Project {
  id: number;
  name: string;
  niche: string;
  target_format: string;
  status: string;
}

interface Job {
  id: number;
  project_id: number | null;
  job_type: string;
  status: string;
  stage: string;
  progress_pct: number;
}

interface NicheCandidate {
  id: number;
  name: string;
  category: string;
  demand_score: number;
  competition_score: number;
  outlier_score: number;
  production_fit_score: number;
  total_score: number;
  status: string;
}

interface ReferenceRecord {
  id: number;
  source: string;
  platform: string;
  mode: string;
  confidence: string;
  contact_sheet_path: string;
}

interface AccessReport {
  source: string;
  platform: string;
  is_valid: boolean;
  access_method: string;
  limitations: string[];
  recommended_action: string;
}

interface ResourceStatusResponse {
  google_ai_pro: {
    subscription_plan: string;
    billing_activation_allowed: boolean;
    additional_monthly_budget_eur: number;
    verified_facts: { resource: string; status: string; programmatic_api: boolean; detail: string }[];
    reported_subscription_benefits_requiring_verification: {
      resource: string;
      programmatic_status: string;
      constraints: string[];
    }[];
    model_providers: {
      id: string;
      tier: string;
      unit_cost_estimate: number | null;
      available: boolean;
      purpose: string;
    }[];
  };
  budget: {
    monthly_unit_budget: number;
    warning_threshold_pct: number;
    hard_stop_at_limit: boolean;
    estimated_units_consumed: number;
    actual_units_consumed: number;
    actual_unit_records_count: number;
    remaining_estimated_units: number;
    utilization_pct: number;
    warning_active: boolean;
    budget_exceeded: boolean;
    cache_hits_this_month: number;
    failed_requests_this_month: number;
    warnings: string[];
    cloud_gpu_enabled: boolean;
    cloud_storage_enabled: boolean;
    allow_private_recording_upload: boolean;
    cloud_storage_provider: string;
    cloud_storage_target: string;
  };
  hardware: {
    logical_cpus: number;
    ram_total_gb: number | null;
    ram_free_gb: number | null;
    ram_used_pct: number | null;
    data_disk_free_gb: number;
    data_disk_total_gb: number;
    local_cuda_available: boolean;
    local_gpu_note: string;
    google_drive_desktop_installed: boolean;
  };
  cloud_storage: {
    enabled: boolean;
    provider: string;
    target: string;
    google_drive_desktop_detected: boolean;
    google_drive_oauth_connected: boolean;
    reported_subscription_capacity_tb: number;
    capacity_verification_note: string;
    metrics: {
      total_records: number;
      synced_files: number;
      duplicate_skipped_files: number;
      pending_files: number;
      failed_files: number;
      synced_mb: number;
    };
  };
  cloud_processing_jobs: Job[];
  agent_roles: {
    role: string;
    title: string;
    responsibility: string;
    default_tier: string;
    uses_ai_by_default: boolean;
  }[];
  recent_agent_runs: {
    id: number;
    agent_role: string;
    execution_tier: string;
    task_summary: string;
    status: string;
    cache_hit: boolean;
    duration_ms: number;
    error_message: string;
  }[];
  failed_requests: {
    id: number;
    agent_role: string;
    provider: string;
    status: string;
    error_message: string;
  }[];
}

const API_BASE = "/api";

export default function App() {
  const [activeTab, setActiveTab] = useState<"studio" | "niches" | "resources">("studio");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [doctor, setDoctor] = useState<DoctorResponse | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [niches, setNiches] = useState<NicheCandidate[]>([]);
  const [references, setReferences] = useState<ReferenceRecord[]>([]);
  const [resources, setResources] = useState<ResourceStatusResponse | null>(null);
  const [error, setError] = useState<string>("");

  // Studio form state
  const [projectName, setProjectName] = useState("");
  const [projectNiche, setProjectNiche] = useState("undecided");
  const [targetFormat, setTargetFormat] = useState<"both" | "long_form" | "shorts">("both");

  // Reference URL inspector state
  const [refUrl, setRefUrl] = useState("");
  const [accessReport, setAccessReport] = useState<AccessReport | null>(null);

  // Niche quick evaluator state
  const [nicheName, setNicheName] = useState("");
  const [nicheCategory, setNicheCategory] = useState("education");
  const [obsTitle, setObsTitle] = useState("");
  const [obsViews, setObsViews] = useState("85000");
  const [obsMedian, setObsMedian] = useState("20000");

  // Budget update form
  const [budgetLimitInput, setBudgetLimitInput] = useState("200");
  const [warnThresholdInput, setWarnThresholdInput] = useState("80");

  async function refreshAll() {
    try {
      setError("");
      const [hRes, dRes, pRes, jRes, nRes, rRes, resRes] = await Promise.all([
        fetch(`${API_BASE}/health`),
        fetch(`${API_BASE}/doctor`),
        fetch(`${API_BASE}/projects`),
        fetch(`${API_BASE}/jobs`),
        fetch(`${API_BASE}/niches`),
        fetch(`${API_BASE}/references`),
        fetch(`${API_BASE}/resources/status`),
      ]);
      if (!hRes.ok) throw new Error(`Backend returned HTTP ${hRes.status}`);
      setHealth((await hRes.json()) as HealthResponse);
      if (dRes.ok) setDoctor((await dRes.json()) as DoctorResponse);
      setProjects((await pRes.json()) as Project[]);
      setJobs((await jRes.json()) as Job[]);
      setNiches((await nRes.json()) as NicheCandidate[]);
      setReferences((await rRes.json()) as ReferenceRecord[]);
      if (resRes.ok) {
        const resData = (await resRes.json()) as ResourceStatusResponse;
        setResources(resData);
        setBudgetLimitInput(String(resData.budget.monthly_unit_budget));
        setWarnThresholdInput(String(resData.budget.warning_threshold_pct));
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? `${err.message}. Start FastAPI via uvicorn backend.main:app --reload.`
          : "Unable to reach FastAPI backend."
      );
    }
  }

  useEffect(() => {
    void refreshAll();
  }, []);

  async function handleCreateProject(e: FormEvent) {
    e.preventDefault();
    if (!projectName.trim()) return;
    const res = await fetch(`${API_BASE}/projects`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: projectName.trim(),
        niche: projectNiche.trim() || "undecided",
        target_format: targetFormat,
      }),
    });
    if (res.ok) {
      setProjectName("");
      await refreshAll();
    }
  }

  async function handleInspectReference(e: FormEvent) {
    e.preventDefault();
    if (!refUrl.trim()) return;
    const res = await fetch(`${API_BASE}/reference/inspect`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: refUrl.trim() }),
    });
    if (res.ok) {
      setAccessReport((await res.json()) as AccessReport);
    }
  }

  async function handleEvaluateNiche(e: FormEvent) {
    e.preventDefault();
    if (!nicheName.trim() || !obsTitle.trim()) return;
    const res = await fetch(`${API_BASE}/niches/evaluate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: nicheName.trim(),
        category: nicheCategory.trim() || "general",
        observations: [
          {
            title: obsTitle.trim(),
            views: Math.max(0, Number(obsViews) || 0),
            channel_median_views: Math.max(1, Number(obsMedian) || 1),
          },
        ],
      }),
    });
    if (res.ok) {
      setNicheName("");
      setObsTitle("");
      await refreshAll();
    }
  }

  async function handleSaveBudget(e: FormEvent) {
    e.preventDefault();
    const res = await fetch(`${API_BASE}/resources/budget`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        monthly_unit_budget: Number(budgetLimitInput) || 200,
        warning_threshold_pct: Number(warnThresholdInput) || 80,
      }),
    });
    if (res.ok) {
      await refreshAll();
    }
  }

  async function handleRunOrchestratorAudit() {
    await fetch(`${API_BASE}/agents/execute`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        role: "orchestrator",
        task_summary: "dashboard_budget_check",
        payload: {},
        use_cache: false,
      }),
    });
    await refreshAll();
  }

  return (
    <div className="container">
      <header>
        <div>
          <h1>AI Video Studio</h1>
          <p className="subtitle">
            Independent YouTube production platform · Local-first · Google AI Pro resource-aware
          </p>
        </div>
        <div className="badges">
          <span className={`badge ${health ? "ok" : "warn"}`}>
            {health ? `Backend OK v${health.app.app_version}` : "Backend Offline"}
          </span>
          <span className="badge ok">Extra Spend: €0/mo</span>
          <span className="badge ok">Human Publish Approval Required</span>
        </div>
      </header>

      <nav className="tabs">
        <button
          type="button"
          className={`tab ${activeTab === "studio" ? "active" : ""}`}
          onClick={() => setActiveTab("studio")}
        >
          Studio &amp; Doctor
        </button>
        <button
          type="button"
          className={`tab ${activeTab === "niches" ? "active" : ""}`}
          onClick={() => setActiveTab("niches")}
        >
          Niche Discovery &amp; References ({niches.length})
        </button>
        <button
          type="button"
          className={`tab ${activeTab === "resources" ? "active" : ""}`}
          onClick={() => setActiveTab("resources")}
        >
          Resource Control &amp; Agents
        </button>
      </nav>

      {error && <p className="error">{error}</p>}

      {activeTab === "studio" && (
        <>
          <div className="grid">
            <section className="card">
              <h2>Environment Doctor</h2>
              {doctor ? (
                <ul className="list">
                  {doctor.checks.map((c, idx) => (
                    <li key={idx}>
                      <strong>{c.ok === true ? "PASS" : c.ok === false ? "FAIL" : "INFO"}</strong>{" "}
                      · {c.label}
                      <div className="muted">{c.detail}</div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted">Waiting for /api/doctor...</p>
              )}
            </section>

            <section className="card">
              <h2>Private Storage &amp; Governance</h2>
              {health ? (
                <dl className="kv">
                  <dt>Data Root</dt>
                  <dd>{health.app.data_root}</dd>
                  <dt>SQLite DB</dt>
                  <dd>{health.app.db_path}</dd>
                  <dt>Model Caches</dt>
                  <dd>{health.app.models_dir}</dd>
                  <dt>Whisper Mode</dt>
                  <dd>
                    {health.app.whisper_device} / {health.app.whisper_compute_type}
                  </dd>
                  <dt>AI Provider</dt>
                  <dd>{health.ai_provider.name}</dd>
                  <dt>Voice TTS</dt>
                  <dd>{health.voice_tts.provider}</dd>
                  <dt>Auto-Publish</dt>
                  <dd>
                    {health.governance.allow_auto_publish ? "Enabled" : "Disabled (Protected)"}
                  </dd>
                </dl>
              ) : (
                <p className="muted">Loading settings...</p>
              )}
            </section>
          </div>

          <div className="grid">
            <section className="card">
              <h2>Projects ({projects.length})</h2>
              <form onSubmit={handleCreateProject}>
                <input
                  type="text"
                  placeholder="New project title (e.g. Niche Discovery Batch 1)"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                />
                <input
                  type="text"
                  placeholder="Niche (default: undecided)"
                  value={projectNiche}
                  onChange={(e) => setProjectNiche(e.target.value)}
                />
                <select
                  value={targetFormat}
                  onChange={(e) =>
                    setTargetFormat(e.target.value as "both" | "long_form" | "shorts")
                  }
                >
                  <option value="both">Both (16:9 + 9:16 Shorts)</option>
                  <option value="long_form">Long-form (16:9)</option>
                  <option value="shorts">YouTube Shorts (9:16)</option>
                </select>
                <button type="submit">Create Project</button>
              </form>
              <ul className="list">
                {projects.length === 0 ? (
                  <li className="muted">No projects yet.</li>
                ) : (
                  projects.map((p) => (
                    <li key={p.id}>
                      <strong>{p.name}</strong> · {p.niche} · {p.target_format} ({p.status})
                    </li>
                  ))
                )}
              </ul>
            </section>

            <section className="card">
              <h2>Resumable Processing Jobs ({jobs.length})</h2>
              <ul className="list">
                {jobs.length === 0 ? (
                  <li className="muted">No queued jobs yet. Checkpoints persist in SQLite.</li>
                ) : (
                  jobs.map((j) => (
                    <li key={j.id}>
                      <strong>#{j.id}</strong> [{j.job_type}] · {j.status} · stage: {j.stage} (
                      {j.progress_pct}%)
                    </li>
                  ))
                )}
              </ul>
            </section>
          </div>
        </>
      )}

      {activeTab === "niches" && (
        <>
          <div className="grid">
            <section className="card">
              <h2>Evidence-Based Niche Scorer (0 AI Units)</h2>
              <form onSubmit={handleEvaluateNiche}>
                <div className="row">
                  <input
                    type="text"
                    placeholder="Candidate niche name"
                    value={nicheName}
                    onChange={(e) => setNicheName(e.target.value)}
                  />
                  <input
                    type="text"
                    placeholder="Category (e.g. tech, history)"
                    value={nicheCategory}
                    onChange={(e) => setNicheCategory(e.target.value)}
                  />
                </div>
                <input
                  type="text"
                  placeholder="Observed outlier video title"
                  value={obsTitle}
                  onChange={(e) => setObsTitle(e.target.value)}
                />
                <div className="row">
                  <input
                    type="number"
                    placeholder="Video views"
                    value={obsViews}
                    onChange={(e) => setObsViews(e.target.value)}
                  />
                  <input
                    type="number"
                    placeholder="Channel median views"
                    value={obsMedian}
                    onChange={(e) => setObsMedian(e.target.value)}
                  />
                </div>
                <button type="submit">Score &amp; Store Evidence in SQLite</button>
              </form>
              <ul className="list">
                {niches.length === 0 ? (
                  <li className="muted">No evaluated niches stored yet.</li>
                ) : (
                  niches.map((n) => (
                    <li key={n.id}>
                      <strong>{n.name}</strong> ({n.category}) — Score:{" "}
                      <strong>{n.total_score}/100</strong>
                      <div className="muted">
                        Demand {n.demand_score} · Outlier {n.outlier_score} · Room{" "}
                        {n.competition_score} · Local Fit {n.production_fit_score}
                      </div>
                    </li>
                  ))
                )}
              </ul>
            </section>

            <section className="card">
              <h2>Video Reference Inspector</h2>
              <form onSubmit={handleInspectReference}>
                <input
                  type="url"
                  placeholder="Paste YouTube, Instagram, or Facebook URL"
                  value={refUrl}
                  onChange={(e) => setRefUrl(e.target.value)}
                />
                <button type="submit">Assess Platform Access</button>
              </form>
              {accessReport && (
                <div style={{ marginTop: 12 }}>
                  <p>
                    <strong>Platform:</strong> {accessReport.platform} ·{" "}
                    <strong>Valid:</strong> {accessReport.is_valid ? "Yes" : "No"}
                  </p>
                  <p className="muted">{accessReport.recommended_action}</p>
                  <ul className="list">
                    {accessReport.limitations.map((lim, i) => (
                      <li key={i}>{lim}</li>
                    ))}
                  </ul>
                </div>
              )}

              <h3>Stored Reference Analyses ({references.length})</h3>
              <ul className="list">
                {references.length === 0 ? (
                  <li className="muted">
                    No local analyses stored yet. Analyze uploaded videos via
                    /api/references/analyze-local.
                  </li>
                ) : (
                  references.map((r) => (
                    <li key={r.id}>
                      <strong>#{r.id}</strong> [{r.platform}] ({r.mode}, confidence: {r.confidence})
                      <div className="muted">{r.source}</div>
                    </li>
                  ))
                )}
              </ul>
            </section>
          </div>
        </>
      )}

      {activeTab === "resources" && resources && (
        <>
          {resources.budget.warnings.map((w, idx) => (
            <div className="alert" key={idx}>
              <strong>Quota / Budget Warning:</strong> {w}
            </div>
          ))}

          <div className="grid">
            <section className="card">
              <h2>Monthly AI Unit Budget</h2>
              <dl className="kv">
                <dt>Configured Limit</dt>
                <dd>{resources.budget.monthly_unit_budget} units / month</dd>
                <dt>Estimated Consumed</dt>
                <dd>{resources.budget.estimated_units_consumed} units</dd>
                <dt>Actual Reported</dt>
                <dd>
                  {resources.budget.actual_unit_records_count > 0
                    ? `${resources.budget.actual_units_consumed} units (${resources.budget.actual_unit_records_count} records)`
                    : "No provider billing telemetry yet"}
                </dd>
                <dt>Remaining (Est.)</dt>
                <dd>{resources.budget.remaining_estimated_units} units</dd>
                <dt>Cache Hits</dt>
                <dd>{resources.budget.cache_hits_this_month} saved calls</dd>
                <dt>Failed / Blocked</dt>
                <dd>{resources.budget.failed_requests_this_month}</dd>
              </dl>
              <div className="progress-track">
                <div
                  className={`progress-fill ${
                    resources.budget.budget_exceeded
                      ? "err"
                      : resources.budget.warning_active
                        ? "warn"
                        : ""
                  }`}
                  style={{ width: `${Math.min(100, resources.budget.utilization_pct)}%` }}
                />
              </div>
              <form onSubmit={handleSaveBudget}>
                <div className="row">
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={budgetLimitInput}
                    onChange={(e) => setBudgetLimitInput(e.target.value)}
                    title="Monthly unit budget"
                  />
                  <input
                    type="number"
                    min="10"
                    max="100"
                    value={warnThresholdInput}
                    onChange={(e) => setWarnThresholdInput(e.target.value)}
                    title="Warning threshold %"
                  />
                </div>
                <button type="submit">Update Budget Limits</button>
              </form>
            </section>

            <section className="card">
              <h2>Local Hardware &amp; Cloud GPU</h2>
              <dl className="kv">
                <dt>Local CPU</dt>
                <dd>{resources.hardware.logical_cpus} logical cores</dd>
                <dt>Local RAM</dt>
                <dd>
                  {resources.hardware.ram_free_gb ?? "?"} GB free /{" "}
                  {resources.hardware.ram_total_gb ?? "?"} GB total (
                  {resources.hardware.ram_used_pct ?? "?"}% used)
                </dd>
                <dt>Local GPU</dt>
                <dd>{resources.hardware.local_gpu_note}</dd>
                <dt>Data Drive (D:)</dt>
                <dd>
                  {resources.hardware.data_disk_free_gb} GB free /{" "}
                  {resources.hardware.data_disk_total_gb} GB total
                </dd>
                <dt>Cloud GPU Status</dt>
                <dd>
                  {resources.budget.cloud_gpu_enabled
                    ? "Enabled (interactive Colab batch handoff)"
                    : "Disabled (local-first mode)"}
                </dd>
                <dt>Cloud Jobs</dt>
                <dd>{resources.cloud_processing_jobs.length} recorded</dd>
              </dl>
            </section>
          </div>

          <div className="grid">
            <section className="card">
              <h2>Google AI Pro — Verified vs. Reported</h2>
              <h3>Verified Locally / In Antigravity</h3>
              <ul className="list">
                {resources.google_ai_pro.verified_facts.map((f, idx) => (
                  <li key={idx}>
                    <strong>{f.resource}</strong> ({f.status})
                    <div className="muted">{f.detail}</div>
                  </li>
                ))}
              </ul>
              <h3>Reported Benefits (Interactive / Verification Required)</h3>
              <ul className="list">
                {resources.google_ai_pro.reported_subscription_benefits_requiring_verification.map(
                  (b, idx) => (
                    <li key={idx}>
                      <strong>{b.resource}</strong> — {b.programmatic_status}
                      <div className="muted">{b.constraints[0]}</div>
                    </li>
                  )
                )}
              </ul>
            </section>

            <section className="card">
              <h2>Model Providers &amp; 5 TB Cloud Storage</h2>
              <h3>Available Model Providers</h3>
              <ul className="list">
                {resources.google_ai_pro.model_providers.map((m) => (
                  <li key={m.id}>
                    <strong>{m.id}</strong> [{m.tier}] ·{" "}
                    {m.available ? "Available" : "Not configured"}
                    <div className="muted">{m.purpose}</div>
                  </li>
                ))}
              </ul>
              <h3>Cloud Storage Synchronization</h3>
              <dl className="kv">
                <dt>Sync Status</dt>
                <dd>
                  {resources.cloud_storage.enabled
                    ? `Enabled (${resources.cloud_storage.provider})`
                    : "Disabled (Local D: only)"}
                </dd>
                <dt>Drive Desktop / OAuth</dt>
                <dd>
                  Desktop: {resources.cloud_storage.google_drive_desktop_detected ? "Yes" : "No"} ·
                  OAuth: {resources.cloud_storage.google_drive_oauth_connected ? "Yes" : "No"}
                </dd>
                <dt>Synced / Skipped / Pending</dt>
                <dd>
                  {resources.cloud_storage.metrics.synced_files} synced ·{" "}
                  {resources.cloud_storage.metrics.duplicate_skipped_files} deduped ·{" "}
                  {resources.cloud_storage.metrics.pending_files} pending ·{" "}
                  {resources.cloud_storage.metrics.failed_files} failed (
                  {resources.cloud_storage.metrics.synced_mb} MB)
                </dd>
              </dl>
              <p className="muted">{resources.cloud_storage.capacity_verification_note}</p>
            </section>
          </div>

          <div className="grid">
            <section className="card">
              <h2>13 Logical Specialist Agent Roles</h2>
              <button type="button" onClick={() => void handleRunOrchestratorAudit()}>
                Run Orchestrator Budget Audit (0 Units)
              </button>
              <ul className="list">
                {resources.agent_roles.map((r) => (
                  <li key={r.role}>
                    <strong>{r.title}</strong> [{r.default_tier}]
                    <div className="muted">{r.responsibility}</div>
                  </li>
                ))}
              </ul>
            </section>

            <section className="card">
              <h2>Agent Execution History &amp; Failed Requests</h2>
              <h3>Recent Runs ({resources.recent_agent_runs.length})</h3>
              <ul className="list">
                {resources.recent_agent_runs.length === 0 ? (
                  <li className="muted">No agent runs recorded yet.</li>
                ) : (
                  resources.recent_agent_runs.map((run) => (
                    <li key={run.id}>
                      <strong>#{run.id}</strong> {run.agent_role} · {run.status}
                      {run.cache_hit ? " (cache hit)" : ""} · {run.duration_ms}ms
                      <div className="muted">{run.task_summary}</div>
                    </li>
                  ))
                )}
              </ul>
              <h3>Failed / Blocked Requests ({resources.failed_requests.length})</h3>
              <ul className="list">
                {resources.failed_requests.length === 0 ? (
                  <li className="muted">Zero failed or budget-blocked requests.</li>
                ) : (
                  resources.failed_requests.map((f) => (
                    <li key={f.id}>
                      <strong>{f.agent_role}</strong> [{f.status}] — {f.error_message}
                    </li>
                  ))
                )}
              </ul>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
