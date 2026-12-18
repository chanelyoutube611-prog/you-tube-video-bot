import { FormEvent, useState } from "react";
import { apiPatch, apiPost } from "../api";
import { BudgetGauge, HorizontalBarChart } from "../components/Charts";

/* eslint-disable @typescript-eslint/no-explicit-any */

export function PublishingCenterPage({
  packages,
  oauthStatus,
  projects,
  timelines,
  thumbnails,
  activeProjectId,
  onRefresh,
  notify,
}: {
  packages: any[];
  oauthStatus: any;
  projects: any[];
  timelines: any[];
  thumbnails: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [tagsText, setTagsText] = useState("engineering, analysis, documentary");
  const [visibility, setVisibility] = useState("private");
  const [scheduleAt, setScheduleAt] = useState("");
  const [syntheticFlag, setSyntheticFlag] = useState(true);
  const [timelineId, setTimelineId] = useState("");
  const [thumbnailId, setThumbnailId] = useState("");
  const [reviewerName, setReviewerName] = useState("Creator");

  const pid = activeProjectId ?? projects[0]?.id ?? null;

  async function handleCreatePackage(e: FormEvent) {
    e.preventDefault();
    if (!pid) {
      notify("Create a project first.", true);
      return;
    }
    if (!title.trim()) return;
    try {
      await apiPost("/publishing/packages", {
        project_id: pid,
        timeline_id: timelineId ? Number(timelineId) : timelines[0]?.id ?? null,
        thumbnail_id: thumbnailId ? Number(thumbnailId) : thumbnails[0]?.id ?? null,
        title: title.trim(),
        description,
        tags: tagsText.split(",").map((t) => t.trim()).filter(Boolean),
        visibility,
        scheduled_publish_at: scheduleAt.trim(),
        contains_synthetic_media: syntheticFlag,
      });
      setTitle("");
      await onRefresh();
      notify("Created publish package (status: awaiting_human_approval).");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to prepare publish package", true);
    }
  }

  async function handleApprove(pkgId: number) {
    try {
      await apiPost(`/publishing/packages/${pkgId}/approve`, {
        reviewer_name: reviewerName.trim() || "Creator",
        notes: "Human review completed in Publishing Center.",
      });
      await onRefresh();
      notify(`Package #${pkgId} explicitly approved by human.`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Approval failed", true);
    }
  }

  async function handleVerifyDispatch(pkgId: number) {
    try {
      const res = await apiPost<any>(`/publishing/packages/${pkgId}/dispatch`, {});
      notify(`Gate verified! Manifest ready: ${res.manifest_path} (auto_published=${res.auto_published}).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Blocked by Human Publish Approval Gate", true);
    }
  }

  return (
    <>
      <div className="alert">
        <strong>Mandatory Human Approval Gate:</strong> `ALLOW_AUTO_PUBLISH=false` is enforced in backend
        settings and `PublishApprovalGate`. Attempting dispatch before explicit human sign-off returns HTTP 403.
      </div>

      <div className="grid-2">
        <section className="card">
          <h2>Prepare YouTube Release Package</h2>
          <form onSubmit={handleCreatePackage}>
            <input
              maxLength={100}
              placeholder="YouTube Video Title (≤100 chars)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
            <textarea
              placeholder="Description, chapters & source citations (≤5000 chars)..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
            <input
              placeholder="Comma-separated tags (≤500 chars total)"
              value={tagsText}
              onChange={(e) => setTagsText(e.target.value)}
            />
            <div className="row">
              <label>
                Rendered Timeline
                <select value={timelineId} onChange={(e) => setTimelineId(e.target.value)}>
                  <option value="">Latest rendered video</option>
                  {timelines.map((t) => (
                    <option key={t.id} value={t.id}>#{t.id} {t.name} ({t.status})</option>
                  ))}
                </select>
              </label>
              <label>
                Thumbnail
                <select value={thumbnailId} onChange={(e) => setThumbnailId(e.target.value)}>
                  <option value="">Latest thumbnail</option>
                  {thumbnails.map((th) => (
                    <option key={th.id} value={th.id}>#{th.id} {th.headline_text}</option>
                  ))}
                </select>
              </label>
            </div>
            <div className="row">
              <label>
                Visibility
                <select value={visibility} onChange={(e) => setVisibility(e.target.value)}>
                  <option value="private">Private (Recommended First)</option>
                  <option value="unlisted">Unlisted</option>
                  <option value="public">Public</option>
                </select>
              </label>
              <label>
                Optional Schedule (ISO-8601)
                <input
                  placeholder="2027-01-15T16:00:00Z"
                  value={scheduleAt}
                  onChange={(e) => setScheduleAt(e.target.value)}
                />
              </label>
            </div>
            <label style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
              <input
                type="checkbox"
                checked={syntheticFlag}
                onChange={(e) => setSyntheticFlag(e.target.checked)}
              />
              Include YouTube altered / synthetic media disclosure flag
            </label>
            <button type="submit">Build Publish Package Manifest</button>
          </form>
        </section>

        <section className="card">
          <h2>YouTube OAuth Configuration &amp; Release Queue ({packages.length})</h2>
          {oauthStatus && (
            <dl className="kv" style={{ marginBottom: 14 }}>
              <dt>OAuth Client JSON</dt>
              <dd>{oauthStatus.oauth_client_secret_present ? "Present" : "Not configured"}</dd>
              <dt>Expected Private Path</dt>
              <dd className="muted">{oauthStatus.expected_client_secret_path}</dd>
              <dt>Auto-Publish</dt>
              <dd>Hard-Disabled</dd>
            </dl>
          )}
          <label>
            Human Reviewer Name for Sign-Off
            <input value={reviewerName} onChange={(e) => setReviewerName(e.target.value)} />
          </label>
          <ul className="list">
            {packages.length === 0 ? (
              <li className="muted">No publish packages prepared yet.</li>
            ) : (
              packages.map((pkg) => (
                <li key={pkg.id}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <strong>#{pkg.id} {pkg.title}</strong>
                    <span className={`badge ${pkg.upload_status === "approved_ready" ? "ok" : "warn"}`}>
                      {pkg.upload_status}
                    </span>
                  </div>
                  <div className="muted">Visibility: {pkg.visibility} · Manifest: {pkg.package_manifest_path}</div>
                  <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                    {pkg.upload_status !== "approved_ready" && (
                      <button type="button" onClick={() => void handleApprove(pkg.id)}>
                        Approve as Human Reviewer
                      </button>
                    )}
                    <button
                      type="button"
                      className="secondary"
                      onClick={() => void handleVerifyDispatch(pkg.id)}
                    >
                      Verify Gate &amp; Handoff
                    </button>
                  </div>
                </li>
              ))
            )}
          </ul>
        </section>
      </div>
    </>
  );
}

export function AnalyticsPage({
  summary,
  snapshots,
  activeProjectId,
  onRefresh,
  notify,
}: {
  summary: any;
  snapshots: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [videoId, setVideoId] = useState("");
  const [title, setTitle] = useState("");
  const [format, setFormat] = useState("long_form");
  const [topic, setTopic] = useState("engineering");
  const [views, setViews] = useState("12400");
  const [watchHours, setWatchHours] = useState("860");
  const [retPct, setRetPct] = useState("48.5");
  const [subs, setSubs] = useState("145");

  async function handleRecord(e: FormEvent) {
    e.preventDefault();
    if (!videoId.trim() || !title.trim()) return;
    try {
      await apiPost("/analytics/snapshots", {
        project_id: activeProjectId,
        youtube_video_id: videoId.trim(),
        video_title: title.trim(),
        video_format: format,
        topic_label: topic.trim() || "general",
        views: Number(views) || 0,
        watch_time_hours: Number(watchHours) || 0,
        avg_percentage_viewed: retPct ? Number(retPct) : null,
        subscribers_gained: Number(subs) || 0,
      });
      setVideoId("");
      setTitle("");
      await onRefresh();
      notify("Recorded actual channel analytics snapshot.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to record analytics", true);
    }
  }

  const lf = summary?.format_comparison?.long_form ?? { count: 0, views: 0, avg_views: 0, watch_time_hours: 0 };
  const sh = summary?.format_comparison?.shorts ?? { count: 0, views: 0, avg_views: 0, watch_time_hours: 0 };

  return (
    <>
      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-label">Tracked Videos</div>
          <div className="stat-value">{summary?.total_videos_tracked ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Views</div>
          <div className="stat-value">{(summary?.total_views ?? 0).toLocaleString()}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Watch Time (Hours)</div>
          <div className="stat-value">{summary?.total_watch_time_hours ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Subscribers Gained</div>
          <div className="stat-value">{summary?.total_subscribers_gained ?? 0}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Avg Retention %</div>
          <div className="stat-value">
            {summary?.average_retention_pct != null ? `${summary.average_retention_pct}%` : "—"}
          </div>
        </div>
      </div>

      <div className="grid-2">
        <section className="card">
          <h2>Long-Form vs. Shorts Performance Comparison</h2>
          <HorizontalBarChart
            items={[
              {
                label: `Long-Form (16:9) Avg Views (${lf.count} videos)`,
                value: lf.avg_views ?? 0,
                max: Math.max(100, lf.avg_views ?? 0, sh.avg_views ?? 0),
                color: "#38bdf8",
              },
              {
                label: `YouTube Shorts (9:16) Avg Views (${sh.count} videos)`,
                value: sh.avg_views ?? 0,
                max: Math.max(100, lf.avg_views ?? 0, sh.avg_views ?? 0),
                color: "#22c55e",
              },
            ]}
          />
          <h3>Topic Performance Leaderboard</h3>
          <HorizontalBarChart
            items={(summary?.topic_performance ?? []).map((tp: any) => ({
              label: `${tp.topic} (${tp.video_count} videos)`,
              value: tp.avg_views,
              max: Math.max(100, ...(summary?.topic_performance ?? []).map((x: any) => x.avg_views)),
              suffix: " avg views",
            }))}
          />
        </section>

        <section className="card">
          <h2>Record Authorized Performance Snapshot</h2>
          <form onSubmit={handleRecord}>
            <div className="row">
              <input placeholder="YouTube Video ID" value={videoId} onChange={(e) => setVideoId(e.target.value)} />
              <select value={format} onChange={(e) => setFormat(e.target.value)}>
                <option value="long_form">Long-Form (16:9)</option>
                <option value="shorts">Short (9:16)</option>
              </select>
            </div>
            <input placeholder="Video title" value={title} onChange={(e) => setTitle(e.target.value)} />
            <div className="row">
              <label>Topic<input value={topic} onChange={(e) => setTopic(e.target.value)} /></label>
              <label>Views<input type="number" value={views} onChange={(e) => setViews(e.target.value)} /></label>
              <label>Watch Hours<input type="number" step="0.1" value={watchHours} onChange={(e) => setWatchHours(e.target.value)} /></label>
            </div>
            <div className="row">
              <label>Retention %<input type="number" step="0.1" value={retPct} onChange={(e) => setRetPct(e.target.value)} /></label>
              <label>Subscribers Gained<input type="number" value={subs} onChange={(e) => setSubs(e.target.value)} /></label>
            </div>
            <button type="submit">Save Performance Record</button>
          </form>

          {snapshots.length > 0 && (
            <ul className="list">
              {snapshots.slice(0, 6).map((s) => (
                <li key={s.id}>
                  <strong>{s.video_title}</strong> ({s.video_format}) · {s.views.toLocaleString()} views ·{" "}
                  {s.watch_time_hours}h · +{s.subscribers_gained} subs
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </>
  );
}

export function AgentsControlPage({
  roles,
  runs,
  activeProjectId,
  onRefresh,
  notify,
}: {
  roles: any[];
  runs: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [selectedRole, setSelectedRole] = useState("orchestrator");
  const [taskSummary, setTaskSummary] = useState("project_readiness_check");
  const [payloadJson, setPayloadJson] = useState('{"title": "How Suspension Bridges Handle Wind"}');
  const [useCache, setUseCache] = useState(true);
  const [lastOutput, setLastOutput] = useState<string>("");

  async function handleExecute(e: FormEvent) {
    e.preventDefault();
    try {
      const parsed = payloadJson.trim() ? JSON.parse(payloadJson) : {};
      const run = await apiPost<any>("/agents/execute", {
        role: selectedRole,
        task_summary: taskSummary.trim() || "studio_run",
        payload: parsed,
        project_id: activeProjectId,
        use_cache: useCache,
      });
      setLastOutput(JSON.stringify(JSON.parse(run.output_json || "{}"), null, 2));
      await onRefresh();
      notify(`Executed ${run.agent_role} (${run.status}${run.cache_hit ? ", cache hit" : ""}, ${run.duration_ms}ms).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Agent execution failed", true);
    }
  }

  return (
    <div className="grid-2">
      <section className="card">
        <h2>13 Logical Specialist Agent Roles</h2>
        <form onSubmit={handleExecute}>
          <label>
            Specialist Role
            <select value={selectedRole} onChange={(e) => setSelectedRole(e.target.value)}>
              {roles.map((r) => (
                <option key={r.role} value={r.role}>
                  {r.title} [{r.default_tier}]
                </option>
              ))}
            </select>
          </label>
          <input
            value={taskSummary}
            onChange={(e) => setTaskSummary(e.target.value)}
            placeholder="Task summary label"
          />
          <label>
            Structured JSON Payload
            <textarea value={payloadJson} onChange={(e) => setPayloadJson(e.target.value)} />
          </label>
          <label style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <input type="checkbox" checked={useCache} onChange={(e) => setUseCache(e.target.checked)} />
            Enable SHA-256 deduplication cache (conserves monthly AI units)
          </label>
          <button type="submit">Execute Specialist Role</button>
        </form>

        {lastOutput && (
          <>
            <h3>Structured Agent Output</h3>
            <pre className="code-pre">{lastOutput}</pre>
          </>
        )}
      </section>

      <section className="card">
        <h2>Specialist Catalog &amp; Execution Audit Log ({runs.length})</h2>
        <div className="table-wrap" style={{ maxHeight: 230, overflowY: "auto" }}>
          <table>
            <thead>
              <tr><th>Role</th><th>Tier</th><th>Responsibility</th></tr>
            </thead>
            <tbody>
              {roles.map((r) => (
                <tr key={r.role}>
                  <td><strong>{r.title}</strong></td>
                  <td>{r.default_tier}</td>
                  <td className="muted">{r.responsibility}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <h3>Recent Execution History</h3>
        <ul className="list">
          {runs.length === 0 ? (
            <li className="muted">No agent runs yet.</li>
          ) : (
            runs.slice(0, 10).map((r) => (
              <li key={r.id}>
                <strong>#{r.id} {r.agent_role}</strong> ·{" "}
                <span className={`badge ${r.status === "completed" || r.status === "cached" ? "ok" : "warn"}`}>
                  {r.status}
                </span>{" "}
                · {r.duration_ms}ms
                <div className="muted">{r.task_summary}</div>
              </li>
            ))
          )}
        </ul>
      </section>
    </div>
  );
}

export function ResourceMonitorPage({
  resources,
  syncRecords,
  onRefresh,
  notify,
}: {
  resources: any;
  syncRecords: any[];
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const budget = resources?.budget ?? {};
  const [limitInput, setLimitInput] = useState(String(budget.monthly_unit_budget ?? 200));
  const [warnInput, setWarnInput] = useState(String(budget.warning_threshold_pct ?? 80));
  const [cloudEnabled, setCloudEnabled] = useState(Boolean(budget.cloud_storage_enabled));
  const [provider, setProvider] = useState(budget.cloud_storage_provider ?? "none");
  const [targetDir, setTargetDir] = useState(budget.cloud_storage_target ?? "");
  const [backupFilePath, setBackupFilePath] = useState("");
  const [backupCategory, setBackupCategory] = useState("publishing_packages");

  async function handleSaveBudget(e: FormEvent) {
    e.preventDefault();
    try {
      await apiPatch("/resources/budget", {
        monthly_unit_budget: Number(limitInput) || 200,
        warning_threshold_pct: Number(warnInput) || 80,
        cloud_storage_enabled: cloudEnabled,
        cloud_storage_provider: provider,
        cloud_storage_target: targetDir,
      });
      await onRefresh();
      notify("Updated monthly AI unit budget & cloud sync policy.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update settings", true);
    }
  }

  async function handleExportColabBundle() {
    try {
      const b = await apiPost<any>("/resources/colab-bundle", {
        task_type: "whisper_large_v3_batch",
        manifest_items: ["archive_long_interview.mp4"],
      });
      await onRefresh();
      notify(`Exported interactive Colab GPU notebook: ${b.notebook_path}`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Colab export failed", true);
    }
  }

  async function handleRunCloudSync() {
    try {
      const res = await apiPost<any[]>("/cloud/sync/run", {});
      await onRefresh();
      notify(`Processed ${res.length} queued backup item(s).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Cloud sync failed", true);
    }
  }

  async function handleQueueBackup(e: FormEvent) {
    e.preventDefault();
    if (!backupFilePath.trim()) return;
    try {
      const q = await apiPost<any>("/cloud/sync/queue", {
        local_path: backupFilePath.trim(),
        category: backupCategory,
        user_approved: true,
      });
      setBackupFilePath("");
      await onRefresh();
      notify(`Backup item queued (status: ${q.status}).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Queue backup failed", true);
    }
  }

  if (!resources) return <p className="muted">Loading resource monitor...</p>;

  return (
    <>
      {(budget.warnings ?? []).map((w: string, i: number) => (
        <div className="alert" key={i}>{w}</div>
      ))}

      <div className="grid-2">
        <section className="card">
          <h2>200-Unit Monthly AI Allowance &amp; Budget Guard</h2>
          <BudgetGauge
            used={Number(budget.estimated_units_consumed ?? 0)}
            budget={Number(budget.monthly_unit_budget ?? 200)}
            warnPct={Number(budget.warning_threshold_pct ?? 80)}
          />
          <dl className="kv">
            <dt>Estimated Consumed</dt>
            <dd>{budget.estimated_units_consumed} units</dd>
            <dt>Actual Provider Reported</dt>
            <dd>
              {budget.actual_unit_records_count > 0
                ? `${budget.actual_units_consumed} units`
                : "Not reported by provider (using conservative estimates)"}
            </dd>
            <dt>Deduplication Cache Hits</dt>
            <dd>{budget.cache_hits_this_month} saved requests</dd>
            <dt>Blocked / Failed Requests</dt>
            <dd>{budget.failed_requests_this_month}</dd>
          </dl>

          <form onSubmit={handleSaveBudget} style={{ marginTop: 12 }}>
            <div className="row">
              <label>
                Monthly Budget (Units)
                <input type="number" value={limitInput} onChange={(e) => setLimitInput(e.target.value)} />
              </label>
              <label>
                Warning Threshold (%)
                <input type="number" value={warnInput} onChange={(e) => setWarnInput(e.target.value)} />
              </label>
            </div>
            <h3>Optional 5 TB Cloud Storage Archival Target</h3>
            <div className="row">
              <select value={provider} onChange={(e) => setProvider(e.target.value)}>
                <option value="none">Disabled (Local D: Only)</option>
                <option value="local_mirror">Mounted Drive / External Mirror Folder</option>
                <option value="google_drive">Google Drive OAuth Boundary</option>
              </select>
              <input
                placeholder="Mirror path (e.g. D:\ai-video-studio-data\temp\archive)"
                value={targetDir}
                onChange={(e) => setTargetDir(e.target.value)}
              />
            </div>
            <label style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
              <input
                type="checkbox"
                checked={cloudEnabled}
                onChange={(e) => setCloudEnabled(e.target.checked)}
              />
              Enable user-approved archival synchronization
            </label>
            <button type="submit">Save Budget &amp; Cloud Policy</button>
          </form>
        </section>

        <section className="card">
          <h2>Google AI Pro — Verified vs. Reported Entitlements</h2>
          <h3>Verified Active</h3>
          <ul className="list">
            {(resources.google_ai_pro?.verified_facts ?? []).map((f: any, idx: number) => (
              <li key={idx}>
                <strong>{f.resource}</strong> · <span className="badge ok">{f.status}</span>
                <div className="muted">{f.detail}</div>
              </li>
            ))}
          </ul>
          <h3>Reported Benefits &amp; Interactive Constraints</h3>
          <ul className="list">
            {(resources.google_ai_pro?.reported_subscription_benefits_requiring_verification ?? []).map(
              (b: any, idx: number) => (
                <li key={idx}>
                  <strong>{b.resource}</strong>
                  <div className="muted">{b.constraints[0]}</div>
                </li>
              )
            )}
          </ul>
          <div className="row" style={{ marginTop: 12 }}>
            <button type="button" className="secondary" onClick={() => void handleExportColabBundle()}>
              Export Optional Colab GPU Batch Notebook
            </button>
            <button type="button" className="secondary" onClick={() => void handleRunCloudSync()}>
              Run Pending Cloud Sync ({syncRecords.length})
            </button>
          </div>
        </section>
      </div>

      <div className="grid-2">
        <section className="card">
          <h2>Local CPU / RAM / GPU &amp; Model Providers</h2>
          {resources.hardware && (
            <dl className="kv" style={{ marginBottom: 12 }}>
              <dt>Logical CPUs</dt>
              <dd>{resources.hardware.logical_cpus} cores</dd>
              <dt>System RAM</dt>
              <dd>
                {resources.hardware.ram_free_gb ?? "?"} GB free /{" "}
                {resources.hardware.ram_total_gb ?? "?"} GB ({resources.hardware.ram_used_pct ?? "?"}% used)
              </dd>
              <dt>GPU Posture</dt>
              <dd>{resources.hardware.local_gpu_note}</dd>
              <dt>Private Data Drive</dt>
              <dd>
                {resources.hardware.data_disk_free_gb} GB free / {resources.hardware.data_disk_total_gb} GB
              </dd>
            </dl>
          )}
          <ul className="list">
            {(resources.google_ai_pro?.model_providers ?? []).map((mp: any) => (
              <li key={mp.id}>
                <strong>{mp.id}</strong> [{mp.tier}] ·{" "}
                <span className={`badge ${mp.available ? "ok" : "warn"}`}>
                  {mp.available ? "Available" : "Opt-In"}
                </span>
                <div className="muted">{mp.purpose}</div>
              </li>
            ))}
          </ul>
        </section>

        <section className="card">
          <h2>User-Approved Cloud Archival Queue &amp; Failed Requests</h2>
          <form onSubmit={handleQueueBackup}>
            <input
              placeholder="Local file inside D:\ai-video-studio-data\renders\..."
              value={backupFilePath}
              onChange={(e) => setBackupFilePath(e.target.value)}
            />
            <div className="row">
              <select value={backupCategory} onChange={(e) => setBackupCategory(e.target.value)}>
                <option value="publishing_packages">Publishing Packages</option>
                <option value="generated_videos">Generated Videos</option>
                <option value="thumbnails">Thumbnails</option>
                <option value="research_assets">Research Assets</option>
                <option value="project_backups">Project Backups</option>
              </select>
              <button type="submit">Approve &amp; Queue Backup</button>
            </div>
          </form>
          <ul className="list">
            {syncRecords.length === 0 ? (
              <li className="muted">No cloud sync items queued yet.</li>
            ) : (
              syncRecords.slice(0, 6).map((sr) => (
                <li key={sr.id}>
                  <strong>#{sr.id} [{sr.category}]</strong> · {sr.status} ({sr.progress_pct}%)
                  <div className="muted">{sr.local_path}</div>
                </li>
              ))
            )}
          </ul>
          <h3>Failed / Budget-Blocked AI Requests ({(resources.failed_requests ?? []).length})</h3>
          <ul className="list">
            {(resources.failed_requests ?? []).length === 0 ? (
              <li className="muted">Zero failed or budget-blocked requests.</li>
            ) : (
              (resources.failed_requests ?? []).map((fr: any) => (
                <li key={fr.id}>
                  <strong>{fr.agent_role}</strong> [{fr.status}] — {fr.error_message}
                </li>
              ))
            )}
          </ul>
        </section>
      </div>
    </>
  );
}

export function SystemHealthPage({
  doctor,
  health,
  jobs,
  backups,
  onRefresh,
  notify,
}: {
  doctor: any;
  health: any;
  jobs: any[];
  backups: any[];
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  async function handleCreateBackup() {
    try {
      const b = await apiPost<any>("/system/backups/create", {});
      await onRefresh();
      notify(`Created verified SQLite backup (${b.size_bytes} bytes, integrity=${b.integrity_check}).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "SQLite backup failed", true);
    }
  }

  async function handleRestoreBackup(path: string) {
    try {
      const r = await apiPost<any>("/system/backups/restore", { backup_path: path });
      await onRefresh();
      notify(`Restored SQLite backup (integrity=${r.integrity_check}).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Restore failed", true);
    }
  }

  async function handleCancelJob(jobId: number) {
    try {
      await apiPost(`/jobs/${jobId}/cancel`, {});
      await onRefresh();
      notify(`Cancelled job #${jobId}.`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Cancel failed", true);
    }
  }

  return (
    <div className="grid-2">
      <section className="card">
        <h2>Environment Doctor &amp; Hardware Acceleration</h2>
        {doctor ? (
          <ul className="list">
            {doctor.checks.map((c: any, idx: number) => (
              <li key={idx}>
                <span className={`badge ${c.ok === true ? "ok" : c.ok === false ? "err" : "cyan"}`}>
                  {c.ok === true ? "PASS" : c.ok === false ? "FAIL" : "INFO"}
                </span>{" "}
                <strong>{c.label}</strong>
                <div className="muted">{c.detail}</div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">Loading Environment Doctor...</p>
        )}

        {health && (
          <>
            <h3>Storage &amp; Security Configuration</h3>
            <dl className="kv">
              <dt>Private Data Root</dt>
              <dd>{health.app.data_root}</dd>
              <dt>SQLite WAL DB</dt>
              <dd>{health.app.db_path}</dd>
              <dt>Model Caches</dt>
              <dd>{health.app.models_dir}</dd>
              <dt>Auto-Publish</dt>
              <dd>Hard-Disabled (Human Gate Active)</dd>
            </dl>
          </>
        )}
      </section>

      <section className="card">
        <h2>SQLite Online Backups &amp; Job Queue ({jobs.length})</h2>
        <button type="button" onClick={() => void handleCreateBackup()}>
          Create Online WAL-Safe SQLite Backup
        </button>
        <ul className="list">
          {backups.length === 0 ? (
            <li className="muted">No SQLite snapshots created yet.</li>
          ) : (
            backups.slice(0, 5).map((b, idx) => (
              <li
                key={idx}
                style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
              >
                <div>
                  <strong>{b.file_name}</strong>
                  <div className="muted">{b.size_bytes} bytes · {b.modified_at.slice(0, 19)}</div>
                </div>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => void handleRestoreBackup(b.backup_path)}
                >
                  Restore
                </button>
              </li>
            ))
          )}
        </ul>

        <h3>Processing Jobs &amp; Cancellation</h3>
        <ul className="list">
          {jobs.length === 0 ? (
            <li className="muted">No background jobs recorded.</li>
          ) : (
            jobs.slice(0, 8).map((j) => (
              <li
                key={j.id}
                style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
              >
                <div>
                  <strong>#{j.id} [{j.job_type}]</strong> · {j.status} ({j.progress_pct}%)
                  <div className="muted">Stage: {j.stage}</div>
                </div>
                {(j.status === "running" || j.status === "pending") && (
                  <button
                    type="button"
                    className="danger"
                    onClick={() => void handleCancelJob(j.id)}
                  >
                    Cancel
                  </button>
                )}
              </li>
            ))
          )}
        </ul>
      </section>
    </div>
  );
}
