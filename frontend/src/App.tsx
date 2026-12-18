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
  };
  skill: {
    installed: boolean;
    present_files: string[];
    missing_files: string[];
  };
  ai_provider: {
    name: string;
    note: string;
  };
  voice_tts: {
    provider: string;
    installed: boolean;
    note: string;
  };
  governance: {
    additional_monthly_budget_eur: number;
    require_human_publish_approval: boolean;
    allow_auto_publish: boolean;
  };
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

interface AccessReport {
  source: string;
  platform: string;
  is_valid: boolean;
  access_method: string;
  limitations: string[];
  recommended_action: string;
}

const API_BASE = "/api";

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [error, setError] = useState<string>("");

  const [projectName, setProjectName] = useState("");
  const [projectNiche, setProjectNiche] = useState("undecided");
  const [targetFormat, setTargetFormat] = useState<"both" | "long_form" | "shorts">("both");

  const [refUrl, setRefUrl] = useState("");
  const [accessReport, setAccessReport] = useState<AccessReport | null>(null);

  async function refreshDashboard() {
    try {
      setError("");
      const [hRes, pRes, jRes] = await Promise.all([
        fetch(`${API_BASE}/health`),
        fetch(`${API_BASE}/projects`),
        fetch(`${API_BASE}/jobs`),
      ]);
      if (!hRes.ok) throw new Error(`Backend returned HTTP ${hRes.status}`);
      setHealth((await hRes.json()) as HealthResponse);
      setProjects((await pRes.json()) as Project[]);
      setJobs((await jRes.json()) as Job[]);
    } catch (err) {
      setError(
        err instanceof Error
          ? `${err.message}. Start FastAPI via uvicorn backend.main:app --reload.`
          : "Unable to reach FastAPI backend."
      );
    }
  }

  useEffect(() => {
    void refreshDashboard();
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
      await refreshDashboard();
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

  return (
    <div className="container">
      <header>
        <div>
          <h1>AI Video Studio</h1>
          <p className="subtitle">
            Independent YouTube production platform · Local-first · Modular architecture
          </p>
        </div>
        <div className="badges">
          <span className={`badge ${health ? "ok" : "warn"}`}>
            {health ? `Backend OK v${health.app.app_version}` : "Backend Offline"}
          </span>
          <span className="badge ok">Budget: €0/mo</span>
          <span className="badge ok">Human Publish Approval Required</span>
        </div>
      </header>

      {error && <p className="error">{error}</p>}

      <div className="grid">
        <section className="card">
          <h2>Environment &amp; Runtime</h2>
          {health ? (
            <dl className="kv">
              <dt>Python</dt>
              <dd>{health.runtime.python_version}</dd>
              <dt>FFmpeg / FFprobe</dt>
              <dd>
                {health.runtime.ffmpeg_available ? "FFmpeg OK" : "FFmpeg Missing"} ·{" "}
                {health.runtime.ffprobe_available ? "FFprobe OK" : "FFprobe Missing"}
              </dd>
              <dt>SQLite</dt>
              <dd>{health.runtime.sqlite_connected ? "Connected" : "Disconnected"}</dd>
              <dt>Whisper Mode</dt>
              <dd>
                {health.app.whisper_device} / {health.app.whisper_compute_type}
              </dd>
              <dt>Skill Status</dt>
              <dd>
                {health.skill.installed
                  ? `Installed (${health.skill.present_files.length}/6 files)`
                  : `Incomplete (${health.skill.missing_files.join(", ")})`}
              </dd>
              <dt>AI Provider</dt>
              <dd>{health.ai_provider.name}</dd>
              <dt>Voice TTS</dt>
              <dd>{health.voice_tts.provider}</dd>
            </dl>
          ) : (
            <p className="muted">Waiting for backend health endpoint at /api/health.</p>
          )}
        </section>

        <section className="card">
          <h2>Private Storage (Outside Git)</h2>
          {health ? (
            <dl className="kv">
              <dt>Data Root</dt>
              <dd>{health.app.data_root}</dd>
              <dt>SQLite DB</dt>
              <dd>{health.app.db_path}</dd>
              <dt>Model Caches</dt>
              <dd>{health.app.models_dir}</dd>
              <dt>Auto-Publish</dt>
              <dd>{health.governance.allow_auto_publish ? "Enabled" : "Disabled (Protected)"}</dd>
            </dl>
          ) : (
            <p className="muted">Storage layout loads once backend is active.</p>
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
              <li className="muted">No projects yet. Create one to begin niche research.</li>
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
          <h2>Video Reference Inspector</h2>
          <form onSubmit={handleInspectReference}>
            <input
              type="url"
              placeholder="Paste YouTube, Instagram, or Facebook video URL"
              value={refUrl}
              onChange={(e) => setRefUrl(e.target.value)}
            />
            <button type="submit">Assess Source Access</button>
          </form>
          {accessReport && (
            <div style={{ marginTop: 12 }}>
              <p>
                <strong>Platform:</strong> {accessReport.platform} ·{" "}
                <strong>Valid:</strong> {accessReport.is_valid ? "Yes" : "No"}
              </p>
              <p className="muted">{accessReport.recommended_action}</p>
              {accessReport.limitations.length > 0 && (
                <ul className="list">
                  {accessReport.limitations.map((lim, i) => (
                    <li key={i}>{lim}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </section>
      </div>

      <section className="card">
        <h2>Resumable Processing Jobs ({jobs.length})</h2>
        <ul className="list">
          {jobs.length === 0 ? (
            <li className="muted">No queued jobs. Jobs persist checkpoints in SQLite.</li>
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
  );
}
