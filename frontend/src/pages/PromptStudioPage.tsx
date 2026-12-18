import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { apiGet, apiPatch, apiPost, apiUpload } from "../api";

/* eslint-disable @typescript-eslint/no-explicit-any */

interface PromptStudioProps {
  activeProjectId: number | null;
  notify: (msg: string, isErr?: boolean) => void;
  onRefreshStudio: () => Promise<void>;
}

type StudioTab = "library" | "chains" | "compare_and_agents" | "integrations";

const DEFAULT_VARS: Record<string, string> = {
  niche: "Applied Engineering & Systems Explained",
  target_audience: "Curious technical viewers and makers (ages 20-45)",
  video_length: "10 minutes",
  tone: "analytical, documentary, high-clarity",
  language: "English",
  platform: "YouTube Long-Form",
};

export function PromptStudioPage({
  activeProjectId,
  notify,
  onRefreshStudio,
}: PromptStudioProps) {
  const [tab, setTab] = useState<StudioTab>("library");

  // Metadata & Library state
  const [meta, setMeta] = useState<any>(null);
  const [templates, setTemplates] = useState<any[]>([]);
  const [categoryFilter, setCategoryFilter] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [favouritesOnly, setFavouritesOnly] = useState<boolean>(false);

  // Selected / Builder template state
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [title, setTitle] = useState("Evidence-Based Niche Discovery Matrix");
  const [category, setCategory] = useState("Niche Discovery");
  const [description, setDescription] = useState("");
  const [systemInstructions, setSystemInstructions] = useState("");
  const [templateBody, setTemplateBody] = useState("");
  const [tagsInput, setTagsInput] = useState("youtube, studio");
  const [changeNote, setChangeNote] = useState("Refined variable constraints");
  const [vars, setVars] = useState<Record<string, string>>(DEFAULT_VARS);
  const [targetModel, setTargetModel] = useState<string>("antigravity");

  // Preview, Evaluation, Versions, Model Export
  const [preview, setPreview] = useState<any>(null);
  const [evalResult, setEvalResult] = useState<any>(null);
  const [versions, setVersions] = useState<any[]>([]);
  const [exportedPrompt, setExportedPrompt] = useState<string>("");

  // Production Chains
  const [chains, setChains] = useState<any[]>([]);
  const [chainRuns, setChainRuns] = useState<any[]>([]);
  const [selectedChainId, setSelectedChainId] = useState<number | null>(null);
  const [activeRunId, setActiveRunId] = useState<number | null>(null);
  const [stageEdits, setStageEdits] = useState<Record<number, string>>({});
  const [reviewerName, setReviewerName] = useState<string>("Studio Producer");

  // Compare, Agent Instruction Generator, Import/Export & History
  const [compareAId, setCompareAId] = useState<number | null>(null);
  const [compareBId, setCompareBId] = useState<number | null>(null);
  const [compareReport, setCompareReport] = useState<any>(null);
  const [agentName, setAgentName] = useState("YouTube Retention & Hook Architect");
  const [agentSummary, setAgentSummary] = useState(
    "Audits opening 30-second hooks, visual contrast beats, and mid-roll retention resets."
  );
  const [agentTasksText, setAgentTasksText] = useState(
    "Verify opening tension lands within 5 seconds\nAlign first visual frame with thumbnail promise\nInsert mid-roll pattern interrupt at 40% mark"
  );
  const [generatedAgentMd, setGeneratedAgentMd] = useState<string>("");
  const [importJsonText, setImportJsonText] = useState<string>("");
  const [historyLogs, setHistoryLogs] = useState<any[]>([]);

  // Integrations Hub (Whisper Manager, Reference Resource Transfer, OAuth & Historical Import)
  const [whisperModels, setWhisperModels] = useState<any[]>([]);
  const [transferStatus, setTransferStatus] = useState<any>(null);
  const [driveOauth, setDriveOauth] = useState<any>(null);
  const [ytOauth, setYtOauth] = useState<any>(null);

  const loadPromptData = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (categoryFilter) params.set("category", categoryFilter);
      if (searchQuery.trim()) params.set("search", searchQuery.trim());
      if (favouritesOnly) params.set("favourites_only", "true");
      const qs = params.toString() ? `?${params.toString()}` : "";

      const [m, tmpls, chs, runs, hist, wm, tr, dOa, yOa] = await Promise.all([
        apiGet<any>("/prompts/metadata"),
        apiGet<any[]>(`/prompts/templates${qs}`),
        apiGet<any[]>("/prompts/chains"),
        apiGet<any[]>("/prompts/chains/runs"),
        apiGet<any[]>("/prompts/history"),
        apiGet<any[]>("/whisper/models"),
        apiGet<any>("/references/transfer-status"),
        apiGet<any>("/oauth/google_drive/status"),
        apiGet<any>("/oauth/youtube/status"),
      ]);
      setMeta(m);
      setTemplates(tmpls);
      setChains(chs);
      setChainRuns(runs);
      setHistoryLogs(hist);
      setWhisperModels(wm);
      setTransferStatus(tr);
      setDriveOauth(dOa);
      setYtOauth(yOa);

      if (chs.length > 0 && selectedChainId === null) {
        setSelectedChainId(chs[0].id);
      }
      if (runs.length > 0 && activeRunId === null) {
        setActiveRunId(runs[0].id);
      }
      if (tmpls.length > 0 && selectedId === null) {
        selectTemplate(tmpls[0]);
        setCompareAId(tmpls[0].id);
        setCompareBId(tmpls[Math.min(1, tmpls.length - 1)].id);
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load Prompt Studio.", true);
    }
  }, [activeRunId, categoryFilter, favouritesOnly, notify, searchQuery, selectedChainId, selectedId]);

  useEffect(() => {
    void loadPromptData();
  }, [loadPromptData]);

  const selectTemplate = (t: any) => {
    setSelectedId(t.id);
    setTitle(t.title);
    setCategory(t.category);
    setDescription(t.description || "");
    setSystemInstructions(t.system_instructions || "");
    setTemplateBody(t.template_body || "");
    try {
      const parsedTags = JSON.parse(t.tags_json || "[]");
      setTagsInput(Array.isArray(parsedTags) ? parsedTags.join(", ") : "");
    } catch {
      setTagsInput("");
    }
    void apiGet<any[]>(`/prompts/templates/${t.id}/versions`)
      .then(setVersions)
      .catch(() => setVersions([]));
  };

  // Live preview whenever template body, system instructions, or variables change
  useEffect(() => {
    if (!templateBody.trim()) {
      setPreview(null);
      return;
    }
    const timer = setTimeout(() => {
      void apiPost<any>("/prompts/preview", {
        template_body: templateBody,
        system_instructions: systemInstructions,
        values: vars,
      })
        .then(setPreview)
        .catch(() => undefined);
    }, 140);
    return () => clearTimeout(timer);
  }, [templateBody, systemInstructions, vars]);

  const handleSaveTemplate = async (asNew: boolean) => {
    try {
      const tags = tagsInput
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const saved =
        asNew || selectedId === null
          ? await apiPost<any>("/prompts/templates", {
              title,
              category,
              description,
              system_instructions: systemInstructions,
              template_body: templateBody,
              default_values: vars,
              tags,
              change_note: changeNote || "Created custom prompt",
            })
          : await apiPatch<any>(`/prompts/templates/${selectedId}`, {
              title,
              category,
              description,
              system_instructions: systemInstructions,
              template_body: templateBody,
              default_values: vars,
              tags,
              change_note: changeNote || "Updated template",
            });
      notify(`Saved template "${saved.title}" (v${saved.current_version}, score ${saved.quality_score}/100).`);
      selectTemplate(saved);
      await loadPromptData();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save prompt template.", true);
    }
  };

  const handleToggleFavourite = async (t: any) => {
    try {
      await apiPatch(`/prompts/templates/${t.id}`, {
        is_favourite: !t.is_favourite,
        change_note: "Toggled favourite",
      });
      await loadPromptData();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update favourite.", true);
    }
  };

  const handleRestoreVersion = async (versionNum: number) => {
    if (selectedId === null) return;
    try {
      const restored = await apiPost<any>(
        `/prompts/templates/${selectedId}/restore/${versionNum}`
      );
      notify(`Restored "${restored.title}" from v${versionNum} -> v${restored.current_version}.`);
      selectTemplate(restored);
      await loadPromptData();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Version restore failed.", true);
    }
  };

  const handleRunTestAndEval = async () => {
    try {
      const res = await apiPost<any>("/prompts/test", {
        template_id: selectedId,
        project_id: activeProjectId,
        template_body: templateBody,
        system_instructions: systemInstructions,
        values: vars,
        target_model: targetModel,
      });
      setEvalResult(res);
      notify(
        `Prompt evaluation: ${res.evaluation.total_score}/100 (${res.passed ? "READY" : "NEEDS REFINEMENT"}).`
      );
      await loadPromptData();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Evaluation failed.", true);
    }
  };

  const handleExportForModel = async () => {
    try {
      const res = await apiPost<any>("/prompts/export-model", {
        title,
        template_body: templateBody,
        system_instructions: systemInstructions,
        values: vars,
        target_model: targetModel,
      });
      setExportedPrompt(res.exported_text);
      notify(`Formatted prompt for ${res.profile.label} (~${res.estimated_tokens} tokens).`);
      await loadPromptData();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Export failed.", true);
    }
  };

  const handleStartChain = async () => {
    if (selectedChainId === null) return;
    try {
      const run = await apiPost<any>("/prompts/chains/runs", {
        chain_id: selectedChainId,
        project_id: activeProjectId,
        variables: vars,
      });
      setActiveRunId(run.id);
      notify(`Started 10-stage production chain run #${run.id}.`);
      await loadPromptData();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Could not start chain.", true);
    }
  };

  const handleUpdateStage = async (
    runId: number,
    stageIdx: number,
    editedText: string,
    approve: boolean
  ) => {
    try {
      const updated = await apiPatch<any>(
        `/prompts/chains/runs/${runId}/stages/${stageIdx}`,
        {
          edited_output: editedText,
          approve_stage: approve,
          reviewer_name: reviewerName,
          notes: approve ? "Reviewed and approved in Prompt Studio" : "Manual edit saved",
        }
      );
      notify(
        approve
          ? `Approved stage #${stageIdx + 1} (Chain status: ${updated.status}).`
          : `Saved manual edits for stage #${stageIdx + 1}.`
      );
      await loadPromptData();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Stage update failed.", true);
    }
  };

  const handleRunCompare = async () => {
    const a = templates.find((t) => t.id === compareAId);
    const b = templates.find((t) => t.id === compareBId);
    if (!a || !b) {
      notify("Select both Variant A and Variant B templates to compare.", true);
      return;
    }
    try {
      const res = await apiPost<any>("/prompts/compare", {
        prompt_a_title: a.title,
        prompt_a_body: a.template_body,
        prompt_a_system: a.system_instructions,
        prompt_b_title: b.title,
        prompt_b_body: b.template_body,
        prompt_b_system: b.system_instructions,
        values: vars,
      });
      setCompareReport(res);
      notify(`Comparison complete — Winner: Variant ${res.winner}.`);
      await loadPromptData();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Comparison failed.", true);
    }
  };

  const handleGenerateAgentMd = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const tasks = agentTasksText
        .split("\n")
        .map((l) => l.trim())
        .filter(Boolean);
      const res = await apiPost<any>("/prompts/agent-instructions", {
        agent_name: agentName,
        role_summary: agentSummary,
        primary_tasks: tasks,
        target_platform: targetModel,
        variables: vars,
      });
      setGeneratedAgentMd(res.instruction_markdown);
      notify(`Generated ${res.target_platform} specialist agent instructions (${res.slug}).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Generator failed.", true);
    }
  };

  const handleExportLibrary = async () => {
    try {
      const bundle = await apiGet<any>("/prompts/export?include_builtins=true");
      setImportJsonText(JSON.stringify(bundle, null, 2));
      notify(`Exported ${bundle.template_count} templates and ${bundle.chain_count} production chains.`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Library export failed.", true);
    }
  };

  const handleImportLibrary = async () => {
    try {
      const parsed = JSON.parse(importJsonText);
      const res = await apiPost<any>("/prompts/import", parsed);
      notify(`Imported ${res.imported} new and updated ${res.updated} existing prompt templates.`);
      await loadPromptData();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Invalid JSON bundle.", true);
    }
  };

  const activeRun = useMemo(
    () => chainRuns.find((r) => r.id === activeRunId) ?? chainRuns[0] ?? null,
    [activeRunId, chainRuns]
  );

  const activeRunStages: any[] = useMemo(() => {
    if (!activeRun) return [];
    try {
      return JSON.parse(activeRun.stage_outputs_json || "[]");
    } catch {
      return [];
    }
  }, [activeRun]);

  return (
    <div>
      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-label">Prompt Templates</div>
          <div className="stat-value">{templates.length}</div>
          <div className="stat-sub">
            {meta?.categories?.length ?? 21} YouTube categories · €0 offline
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Favourites</div>
          <div className="stat-value">
            {templates.filter((t) => t.is_favourite).length}
          </div>
          <div className="stat-sub">Starred reusable templates</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Production Chains</div>
          <div className="stat-value">{chains.length}</div>
          <div className="stat-sub">10 human-editable stages</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Prompt Usage Logs</div>
          <div className="stat-value">{historyLogs.length}</div>
          <div className="stat-sub">Tests, comparisons & exports</div>
        </div>
      </div>

      <div className="card" style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <button
          type="button"
          className={tab === "library" ? "" : "secondary"}
          onClick={() => setTab("library")}
        >
          1. Prompt Library & Builder
        </button>
        <button
          type="button"
          className={tab === "chains" ? "" : "secondary"}
          onClick={() => setTab("chains")}
        >
          2. 10-Stage Production Chains
        </button>
        <button
          type="button"
          className={tab === "compare_and_agents" ? "" : "secondary"}
          onClick={() => setTab("compare_and_agents")}
        >
          3. Compare, Agent Generator & Import/Export
        </button>
        <button
          type="button"
          className={tab === "integrations" ? "" : "secondary"}
          onClick={() => setTab("integrations")}
        >
          4. Whisper, OAuth & Resource Transfer Hub
        </button>
      </div>

      {tab === "library" && (
        <>
          <div className="card">
            <h2>
              <span>Global Studio Variables (Live Substitution)</span>
              <span className="badge cyan">6 Standard Variables</span>
            </h2>
            <div className="row">
              {Object.keys(DEFAULT_VARS).map((vKey) => (
                <label key={vKey}>
                  {`{{${vKey}}}`}
                  <input
                    value={vars[vKey] ?? ""}
                    onChange={(e) => setVars((prev) => ({ ...prev, [vKey]: e.target.value }))}
                  />
                </label>
              ))}
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h2>
                <span>21-Category YouTube Prompt Library</span>
                <span className="badge ok">{templates.length} Templates</span>
              </h2>
              <div className="row" style={{ marginBottom: 10 }}>
                <label>
                  Category Filter
                  <select
                    value={categoryFilter}
                    onChange={(e) => setCategoryFilter(e.target.value)}
                  >
                    <option value="">All 21 Categories</option>
                    {(meta?.categories ?? []).map((cat: string) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Search Keywords / Tags
                  <input
                    placeholder="Search hooks, SEO, retention, shorts..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                  />
                </label>
              </div>
              <label style={{ flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 10 }}>
                <input
                  type="checkbox"
                  checked={favouritesOnly}
                  onChange={(e) => setFavouritesOnly(e.target.checked)}
                />
                Show Favourites Only
              </label>

              <div style={{ maxHeight: 520, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8 }}>
                {templates.map((t) => (
                  <div
                    key={t.id}
                    style={{
                      padding: 10,
                      borderRadius: 8,
                      border:
                        selectedId === t.id
                          ? "1px solid var(--cyan)"
                          : "1px solid var(--border)",
                      background: "var(--bg-panel-alt)",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 8,
                    }}
                  >
                    <div
                      style={{ cursor: "pointer", flex: 1 }}
                      onClick={() => selectTemplate(t)}
                    >
                      <div style={{ fontWeight: 600, color: "var(--text-strong)" }}>
                        {t.title}
                      </div>
                      <div className="muted" style={{ fontSize: "0.76rem" }}>
                        {t.category} · v{t.current_version} · Rubric {t.quality_score}/100 · Used {t.usage_count}x
                      </div>
                    </div>
                    <button
                      type="button"
                      className="secondary"
                      onClick={() => void handleToggleFavourite(t)}
                      aria-label={`Favourite ${t.title}`}
                    >
                      {t.is_favourite ? "★ Fav" : "☆"}
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="card">
              <h2>
                <span>Prompt Builder, Versioning & Multi-Model Export</span>
                <span className="badge cyan">
                  {selectedId ? `Template #${selectedId}` : "New Draft"}
                </span>
              </h2>
              <div className="row">
                <label>
                  Prompt Title
                  <input value={title} onChange={(e) => setTitle(e.target.value)} />
                </label>
                <label>
                  Category
                  <select value={category} onChange={(e) => setCategory(e.target.value)}>
                    {(meta?.categories ?? [category]).map((cat: string) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <label style={{ marginTop: 8 }}>
                Description
                <input
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </label>
              <label style={{ marginTop: 8 }}>
                System Instructions / Guardrails
                <textarea
                  rows={2}
                  value={systemInstructions}
                  onChange={(e) => setSystemInstructions(e.target.value)}
                />
              </label>
              <label style={{ marginTop: 8 }}>
                Template Body (use `{"{{niche}}"}`, `{"{{target_audience}}"}`, `{"{{video_length}}"}`, `{"{{tone}}"}`, `{"{{language}}"}`, `{"{{platform}}"}`)
                <textarea
                  rows={7}
                  value={templateBody}
                  onChange={(e) => setTemplateBody(e.target.value)}
                />
              </label>
              <div className="row" style={{ marginTop: 8 }}>
                <label>
                  Tags (comma-separated)
                  <input value={tagsInput} onChange={(e) => setTagsInput(e.target.value)} />
                </label>
                <label>
                  Version Change Note
                  <input value={changeNote} onChange={(e) => setChangeNote(e.target.value)} />
                </label>
                <label>
                  Target Model Profile
                  <select
                    value={targetModel}
                    onChange={(e) => setTargetModel(e.target.value)}
                  >
                    <option value="antigravity">Antigravity (Gemini 4 Agent)</option>
                    <option value="claude">Claude / Claude Code (XML)</option>
                    <option value="codex">OpenAI Codex (Task Spec)</option>
                    <option value="gemini">Google Gemini (System + User)</option>
                    <option value="local">Local CPU Model (Compact)</option>
                  </select>
                </label>
              </div>

              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 12 }}>
                <button type="button" onClick={() => void handleSaveTemplate(false)}>
                  Save Version Update
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => void handleSaveTemplate(true)}
                >
                  Save as New Template
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => void handleRunTestAndEval()}
                >
                  Test & Evaluate Rubric
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => void handleExportForModel()}
                >
                  Export for {targetModel}
                </button>
              </div>

              {evalResult && (
                <div
                  style={{
                    marginTop: 12,
                    padding: 10,
                    borderRadius: 8,
                    border: "1px solid var(--border-bright)",
                    background: "var(--bg-obsidian)",
                  }}
                >
                  <strong>
                    Evaluation Score: {evalResult.evaluation.total_score}/100 (
                    {evalResult.passed ? "PASSED" : "NEEDS REFINEMENT"})
                  </strong>
                  <div className="muted" style={{ fontSize: "0.78rem", marginTop: 4 }}>
                    Variables: {evalResult.evaluation.dimensions.variable_parameterization}/25 ·
                    Structure: {evalResult.evaluation.dimensions.output_structure}/25 ·
                    Guardrails: {evalResult.evaluation.dimensions.constraints_and_guardrails}/20 ·
                    Role: {evalResult.evaluation.dimensions.system_role_framing}/15 ·
                    Balance: {evalResult.evaluation.dimensions.specificity_and_token_balance}/15
                  </div>
                </div>
              )}

              {versions.length > 0 && (
                <div style={{ marginTop: 12 }}>
                  <h3>Version History ({versions.length})</h3>
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    {versions.map((v) => (
                      <button
                        key={v.id}
                        type="button"
                        className="secondary"
                        onClick={() => void handleRestoreVersion(v.version_number)}
                        title={v.change_note}
                      >
                        Restore v{v.version_number} ({v.change_note})
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h2>
                <span>Live Variable Preview</span>
                <span className="badge ok">
                  {preview ? `~${preview.estimated_tokens} tokens` : "Idle"}
                </span>
              </h2>
              {preview?.unresolved_variables?.length > 0 && (
                <p style={{ color: "var(--warn)", fontSize: "0.82rem" }}>
                  Unresolved variables: {preview.unresolved_variables.join(", ")}
                </p>
              )}
              <pre
                style={{
                  whiteSpace: "pre-wrap",
                  background: "var(--bg-obsidian)",
                  padding: 12,
                  borderRadius: 8,
                  fontSize: "0.8rem",
                  maxHeight: 320,
                  overflowY: "auto",
                }}
              >
                {preview?.combined_preview || "Select or type a prompt template to preview."}
              </pre>
            </div>

            <div className="card">
              <h2>
                <span>Model-Formatted Export Output</span>
                <span className="badge cyan">{targetModel.toUpperCase()}</span>
              </h2>
              <pre
                style={{
                  whiteSpace: "pre-wrap",
                  background: "var(--bg-obsidian)",
                  padding: 12,
                  borderRadius: 8,
                  fontSize: "0.8rem",
                  maxHeight: 320,
                  overflowY: "auto",
                }}
              >
                {exportedPrompt ||
                  "Click 'Export for <model>' above to generate tailored Claude XML, Codex Task Spec, Antigravity workflow, Gemini, or compact Local model instructions."}
              </pre>
            </div>
          </div>
        </>
      )}

      {tab === "chains" && (
        <div className="card">
          <h2>
            <span>
              10-Stage Editable Production Chain (Research → Fact Check → Script → Review → Narration → Scene Plan → Editing → Thumbnail → SEO → Human Approval)
            </span>
            <span className="badge cyan">Human Approval Gate</span>
          </h2>
          <div className="row" style={{ alignItems: "end", marginBottom: 14 }}>
            <label>
              Production Chain Definition
              <select
                value={selectedChainId ?? ""}
                onChange={(e) => setSelectedChainId(Number(e.target.value))}
              >
                {chains.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Human Reviewer Name
              <input
                value={reviewerName}
                onChange={(e) => setReviewerName(e.target.value)}
              />
            </label>
            <button type="button" onClick={() => void handleStartChain()}>
              Initialize New 10-Stage Chain Run
            </button>
          </div>

          {chainRuns.length > 0 && (
            <div style={{ marginBottom: 12 }}>
              <label>
                Active Chain Run
                <select
                  value={activeRun?.id ?? ""}
                  onChange={(e) => setActiveRunId(Number(e.target.value))}
                >
                  {chainRuns.map((r) => (
                    <option key={r.id} value={r.id}>
                      Run #{r.id} — {r.status} (Stage {r.current_stage_index + 1}/10)
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}

          {activeRun ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {activeRunStages.map((st, idx) => {
                const currentText =
                  stageEdits[idx] !== undefined ? stageEdits[idx] : st.edited_output;
                return (
                  <div
                    key={st.stage_key || idx}
                    style={{
                      padding: 12,
                      borderRadius: 10,
                      border: st.approved
                        ? "1px solid rgba(34,197,94,0.45)"
                        : "1px solid var(--border-bright)",
                      background: "var(--bg-panel-alt)",
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        marginBottom: 8,
                      }}
                    >
                      <strong>
                        Stage {st.stage_number}: {st.title} ({st.template_slug})
                      </strong>
                      <span className={`badge ${st.approved ? "ok" : "warn"}`}>
                        {st.approved
                          ? `Approved by ${st.reviewer_name}`
                          : "Awaiting Review / Edit"}
                      </span>
                    </div>
                    <textarea
                      rows={4}
                      value={currentText}
                      onChange={(e) =>
                        setStageEdits((prev) => ({ ...prev, [idx]: e.target.value }))
                      }
                    />
                    <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
                      <button
                        type="button"
                        className="secondary"
                        onClick={() =>
                          void handleUpdateStage(activeRun.id, idx, currentText, false)
                        }
                      >
                        Save Manual Edit
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          void handleUpdateStage(activeRun.id, idx, currentText, true)
                        }
                      >
                        Approve Stage {st.stage_number}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="muted">
              Click "Initialize New 10-Stage Chain Run" to instantiate all 10 editable stages with your project variables.
            </p>
          )}
        </div>
      )}

      {tab === "compare_and_agents" && (
        <>
          <div className="grid-2">
            <div className="card">
              <h2>Side-by-Side Prompt Comparison (A/B)</h2>
              <div className="row">
                <label>
                  Variant A
                  <select
                    value={compareAId ?? ""}
                    onChange={(e) => setCompareAId(Number(e.target.value))}
                  >
                    {templates.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.title}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Variant B
                  <select
                    value={compareBId ?? ""}
                    onChange={(e) => setCompareBId(Number(e.target.value))}
                  >
                    {templates.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.title}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <button
                type="button"
                style={{ marginTop: 10 }}
                onClick={() => void handleRunCompare()}
              >
                Compare Variants A vs B
              </button>
              {compareReport && (
                <div style={{ marginTop: 12, fontSize: "0.84rem" }}>
                  <p>
                    <strong>Winner: Variant {compareReport.winner}</strong> · Score Delta (A−B):{" "}
                    {compareReport.score_delta_a_minus_b} · Token Delta (A−B):{" "}
                    {compareReport.token_delta_a_minus_b}
                  </p>
                  <p className="muted">
                    A: {compareReport.variant_a.evaluation.total_score}/100 (~
                    {compareReport.variant_a.rendered.estimated_tokens} tok) vs B:{" "}
                    {compareReport.variant_b.evaluation.total_score}/100 (~
                    {compareReport.variant_b.rendered.estimated_tokens} tok)
                  </p>
                </div>
              )}
            </div>

            <div className="card">
              <h2>Agent Instruction & Skill Generator</h2>
              <form onSubmit={handleGenerateAgentMd}>
                <label>
                  Specialist Agent Name
                  <input
                    value={agentName}
                    onChange={(e) => setAgentName(e.target.value)}
                  />
                </label>
                <label>
                  Role Summary
                  <input
                    value={agentSummary}
                    onChange={(e) => setAgentSummary(e.target.value)}
                  />
                </label>
                <label>
                  Primary Tasks (one per line)
                  <textarea
                    rows={3}
                    value={agentTasksText}
                    onChange={(e) => setAgentTasksText(e.target.value)}
                  />
                </label>
                <button type="submit">Generate SKILL.md / Agent Instructions</button>
              </form>
              {generatedAgentMd && (
                <pre
                  style={{
                    whiteSpace: "pre-wrap",
                    background: "var(--bg-obsidian)",
                    padding: 10,
                    borderRadius: 8,
                    fontSize: "0.78rem",
                    marginTop: 10,
                    maxHeight: 220,
                    overflowY: "auto",
                  }}
                >
                  {generatedAgentMd}
                </pre>
              )}
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h2>Prompt Library JSON Import & Export</h2>
              <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
                <button type="button" onClick={() => void handleExportLibrary()}>
                  Export Full JSON Bundle
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => void handleImportLibrary()}
                >
                  Validate & Import JSON Bundle
                </button>
              </div>
              <textarea
                rows={7}
                placeholder='{"schema": "ai_video_studio_prompt_library_v1", "templates": [...]}'
                value={importJsonText}
                onChange={(e) => setImportJsonText(e.target.value)}
              />
            </div>

            <div className="card">
              <h2>Recent Prompt Usage History ({historyLogs.length})</h2>
              <div style={{ maxHeight: 240, overflowY: "auto" }}>
                {historyLogs.length === 0 ? (
                  <p className="muted">No prompt tests or exports logged yet.</p>
                ) : (
                  historyLogs.slice(0, 15).map((h) => (
                    <div
                      key={h.id}
                      style={{
                        padding: "6px 0",
                        borderBottom: "1px solid var(--border)",
                        fontSize: "0.8rem",
                      }}
                    >
                      <strong>#{h.id}</strong> · {h.action} · <code>{h.target_model}</code> ·
                      Score {h.evaluation_score} · {h.notes}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </>
      )}

      {tab === "integrations" && (
        <div className="grid-2">
          <div className="card">
            <h2>
              <span>Whisper CPU INT8 Model Manager</span>
              <span className="badge cyan">D:\ai-video-studio-data\models\whisper</span>
            </h2>
            <p className="muted" style={{ fontSize: "0.82rem" }}>
              Resumable HTTP Range downloader with progress & cancellation for Intel i7-1185G7 CPU INT8 transcription.
            </p>
            {whisperModels.map((wm) => (
              <div
                key={wm.model_size}
                style={{
                  padding: 10,
                  borderRadius: 8,
                  border: "1px solid var(--border)",
                  marginBottom: 8,
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: 8,
                }}
              >
                <div>
                  <strong>{wm.model_size.toUpperCase()}</strong> (~{wm.approx_mb} MB ·{" "}
                  {wm.cpu_int8_speed})
                  <div className="muted" style={{ fontSize: "0.76rem" }}>
                    Status: {wm.status} ({wm.progress_pct}%)
                  </div>
                </div>
                <div style={{ display: "flex", gap: 6 }}>
                  <button
                    type="button"
                    className="secondary"
                    onClick={async () => {
                      try {
                        notify(`Starting download for Whisper '${wm.model_size}'...`);
                        await apiPost(`/whisper/models/${wm.model_size}/download`);
                        notify(`Whisper '${wm.model_size}' ready on D:.`);
                        await loadPromptData();
                      } catch (err) {
                        notify(
                          err instanceof Error ? err.message : "Download failed.",
                          true
                        );
                      }
                    }}
                  >
                    Download / Resume
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    onClick={async () => {
                      await apiPost(`/whisper/models/${wm.model_size}/cancel`);
                      notify(`Requested cancel for Whisper '${wm.model_size}'.`);
                      await loadPromptData();
                    }}
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="card">
            <h2>
              <span>Reference Resource Transfer Importer (6 Checklist Files)</span>
              <span className="badge warn">
                {transferStatus?.present_count ?? 0}/{transferStatus?.total_expected ?? 6} Present
              </span>
            </h2>
            <p className="muted" style={{ fontSize: "0.82rem" }}>
              Upload transferred reports/presets from your original laptop (auto-validates JSON and sanitizes Windows paths; never fabricates missing files).
            </p>
            <input
              type="file"
              accept=".md,.json"
              onChange={async (e) => {
                const f = e.target.files?.[0];
                if (!f) return;
                const fd = new FormData();
                fd.append("file", f);
                fd.append("sanitize_pii", "true");
                try {
                  const res = await apiUpload<any>("/references/transfer-upload", fd);
                  notify(`Imported ${res.filename} -> ${res.subdir}/ (${res.size_bytes} bytes).`);
                  await loadPromptData();
                  await onRefreshStudio();
                } catch (err) {
                  notify(err instanceof Error ? err.message : "Transfer import failed.", true);
                }
              }}
            />
            <div style={{ marginTop: 10, fontSize: "0.78rem" }}>
              {(transferStatus?.items ?? []).map((it: any) => (
                <div
                  key={it.filename}
                  style={{
                    padding: "5px 0",
                    borderBottom: "1px solid var(--border)",
                    display: "flex",
                    justifyContent: "space-between",
                  }}
                >
                  <span>
                    <code>{it.filename}</code> ({it.subdir}/)
                  </span>
                  <span className={`badge ${it.present ? "ok" : "warn"}`}>
                    {it.present ? "Imported" : "Pending Transfer"}
                  </span>
                </div>
              ))}
            </div>

            <h3 style={{ marginTop: 16 }}>Google Drive & YouTube OAuth 2.0 PKCE Status</h3>
            <div className="muted" style={{ fontSize: "0.78rem" }}>
              <div>
                Google Drive OAuth:{" "}
                <strong>{driveOauth?.authorized ? "Authorized" : "Awaiting Client JSON / Consent"}</strong>{" "}
                (<code>{driveOauth?.expected_client_secret_path}</code>)
              </div>
              <div style={{ marginTop: 4 }}>
                YouTube Data API v3 OAuth:{" "}
                <strong>{ytOauth?.authorized ? "Authorized" : "Awaiting Client JSON / Consent"}</strong>{" "}
                (<code>{ytOauth?.expected_client_secret_path}</code> · Auto-Publish Disabled)
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
