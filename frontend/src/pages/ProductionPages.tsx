import { FormEvent, useState } from "react";
import { apiPatch, apiPost, apiUpload, mediaStreamUrl } from "../api";

/* eslint-disable @typescript-eslint/no-explicit-any */

export function ScriptStudioPage({
  scripts,
  topics,
  activeProjectId,
  onRefresh,
  notify,
}: {
  scripts: any[];
  topics: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [format, setFormat] = useState("long_form");
  const [structure, setStructure] = useState("problem_solution");
  const [topicId, setTopicId] = useState("");

  const [editingId, setEditingId] = useState<number | null>(null);
  const [editHook, setEditHook] = useState("");
  const [editBody, setEditBody] = useState("");
  const [editCta, setEditCta] = useState("");

  async function handleGenerate(e: FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    try {
      const doc = await apiPost<any>("/scripts/generate", {
        project_id: activeProjectId,
        topic_id: topicId ? Number(topicId) : null,
        title: title.trim(),
        topic_summary: summary.trim(),
        script_format: format,
        story_structure: structure,
      });
      setTitle("");
      setSummary("");
      setEditingId(doc.id);
      setEditHook(doc.hook_text);
      setEditBody(doc.body_markdown);
      setEditCta(doc.cta_text);
      await onRefresh();
      notify(`Generated original script "${doc.title}" (Script Doctor score: ${doc.quality_score}/100).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Script generation failed", true);
    }
  }

  function startEdit(s: any) {
    setEditingId(s.id);
    setEditHook(s.hook_text);
    setEditBody(s.body_markdown);
    setEditCta(s.cta_text);
  }

  async function handleSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!editingId) return;
    try {
      const updated = await apiPatch<any>(`/scripts/${editingId}`, {
        hook_text: editHook,
        body_markdown: editBody,
        cta_text: editCta,
      });
      await onRefresh();
      notify(`Saved script edits (Quality Score: ${updated.quality_score}/100).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save script", true);
    }
  }

  return (
    <div className="grid-2">
      <section className="card">
        <h2>Generate Original Script &amp; Scene Beats</h2>
        <form onSubmit={handleGenerate}>
          <select value={topicId} onChange={(e) => setTopicId(e.target.value)}>
            <option value="">Optional: Link researched topic</option>
            {topics.map((t) => (
              <option key={t.id} value={t.id}>{t.title}</option>
            ))}
          </select>
          <input
            placeholder="Original episode / Short title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
          <div className="row">
            <select value={format} onChange={(e) => setFormat(e.target.value)}>
              <option value="long_form">Long-Form (16:9)</option>
              <option value="shorts">YouTube Short (9:16)</option>
            </select>
            <select value={structure} onChange={(e) => setStructure(e.target.value)}>
              <option value="problem_solution">Problem → Mechanism → Solution</option>
              <option value="mystery_reveal">Anomaly → Evidence → Reveal</option>
              <option value="case_study">Technical Case Study</option>
              <option value="listicle">Ranked Evidence Listicle</option>
              <option value="chronological">Chronological Breakdown</option>
            </select>
          </div>
          <textarea
            placeholder="Core premise & verified research context..."
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
          />
          <button type="submit">Generate Structured Script (0 AI Units)</button>
        </form>

        <h3>Saved Scripts ({scripts.length})</h3>
        <ul className="list">
          {scripts.map((s) => (
            <li
              key={s.id}
              style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
            >
              <div>
                <strong>#{s.id} {s.title}</strong> ({s.script_format})
                <div className="muted">
                  {s.word_count} words · ~{s.estimated_duration_sec}s · Score {s.quality_score}/100
                </div>
              </div>
              <button type="button" className="secondary" onClick={() => startEdit(s)}>
                Edit
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <h2>Manual Script &amp; Hook Editor</h2>
        {editingId ? (
          <form onSubmit={handleSaveEdit}>
            <label>
              Opening Hook (0–8s)
              <textarea value={editHook} onChange={(e) => setEditHook(e.target.value)} />
            </label>
            <label>
              Scene-by-Scene Script &amp; B-Roll Instructions
              <textarea
                style={{ minHeight: 220 }}
                value={editBody}
                onChange={(e) => setEditBody(e.target.value)}
              />
            </label>
            <label>
              Call to Action
              <input value={editCta} onChange={(e) => setEditCta(e.target.value)} />
            </label>
            <button type="submit">Save &amp; Re-Score Script</button>
          </form>
        ) : (
          <p className="muted">Generate or click "Edit" on a script to customize narration and B-roll cues.</p>
        )}
      </section>
    </div>
  );
}

export function AssetLibraryPage({
  assets,
  activeProjectId,
  onRefresh,
  notify,
}: {
  assets: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [procName, setProcName] = useState("");
  const [procKind, setProcKind] = useState<"video" | "music">("video");
  const [procDur, setProcDur] = useState("4");
  const [procColor, setProcColor] = useState("1e293b");

  const [uploadName, setUploadName] = useState("");
  const [licenseTerms, setLicenseTerms] = useState("Creator Original / All Rights Owned");
  const [sourceType, setSourceType] = useState("self_owned");
  const [attribution, setAttribution] = useState("");

  async function handleGenerateProcedural(e: FormEvent) {
    e.preventDefault();
    if (!procName.trim()) return;
    try {
      await apiPost("/assets/generate-procedural", {
        project_id: activeProjectId,
        asset_name: procName.trim(),
        kind: procKind,
        duration_sec: Number(procDur) || 4,
        color_hex: procColor,
      });
      setProcName("");
      await onRefresh();
      notify("Generated self-owned procedural studio asset.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Procedural generation failed", true);
    }
  }

  async function handleUploadAsset(file: File | null) {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("asset_name", uploadName.trim() || file.name);
    fd.append("source_type", sourceType);
    fd.append("license_terms", licenseTerms);
    fd.append("attribution_text", attribution);
    fd.append("commercial_use_allowed", "true");
    fd.append("rights_verified", "true");
    if (activeProjectId) fd.append("project_id", String(activeProjectId));

    try {
      await apiUpload("/assets/upload", fd);
      setUploadName("");
      await onRefresh();
      notify(`Uploaded and verified asset "${file.name}".`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Asset upload failed", true);
    }
  }

  return (
    <>
      <div className="grid-2">
        <section className="card">
          <h2>Upload Rights-Cleared Media Asset</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            <input
              placeholder="Display title for asset"
              value={uploadName}
              onChange={(e) => setUploadName(e.target.value)}
            />
            <div className="row">
              <select value={sourceType} onChange={(e) => setSourceType(e.target.value)}>
                <option value="self_owned">Self-Owned / Creator Shot</option>
                <option value="cc0_public_domain">CC0 / Public Domain Verified</option>
                <option value="cc_by">Creative Commons (CC-BY)</option>
                <option value="royalty_free_licensed">Royalty-Free Licensed</option>
              </select>
              <input
                placeholder="License terms"
                value={licenseTerms}
                onChange={(e) => setLicenseTerms(e.target.value)}
              />
            </div>
            <input
              placeholder="Attribution credit (required for CC-BY)"
              value={attribution}
              onChange={(e) => setAttribution(e.target.value)}
            />
            <input
              type="file"
              accept="video/*,image/*,audio/*"
              onChange={(e) => void handleUploadAsset(e.target.files?.[0] ?? null)}
            />
          </div>
        </section>

        <section className="card">
          <h2>Generate Self-Owned Procedural B-Roll / BGM</h2>
          <form onSubmit={handleGenerateProcedural}>
            <input
              placeholder="Asset name (e.g. Dark Studio Slate B-Roll)"
              value={procName}
              onChange={(e) => setProcName(e.target.value)}
            />
            <div className="row">
              <select value={procKind} onChange={(e) => setProcKind(e.target.value as any)}>
                <option value="video">Procedural Video Clip (MP4)</option>
                <option value="music">Ambient Background Tone Bed (WAV)</option>
              </select>
              <input
                type="number"
                min="1"
                max="30"
                value={procDur}
                onChange={(e) => setProcDur(e.target.value)}
                title="Duration seconds"
              />
              <input
                value={procColor}
                onChange={(e) => setProcColor(e.target.value)}
                placeholder="Hex color (1e293b)"
              />
            </div>
            <button type="submit">Generate Rights-Cleared Studio Asset</button>
          </form>
        </section>
      </div>

      <div className="card">
        <h2>Rights-Cleared Asset Inventory ({assets.length})</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>Type</th>
                <th>Specs</th>
                <th>Source &amp; License</th>
                <th>Commercial</th>
                <th>Rights</th>
              </tr>
            </thead>
            <tbody>
              {assets.length === 0 ? (
                <tr><td colSpan={7} className="muted">No assets registered yet.</td></tr>
              ) : (
                assets.map((a) => (
                  <tr key={a.id}>
                    <td>#{a.id}</td>
                    <td><strong>{a.asset_name}</strong></td>
                    <td>{a.asset_type}</td>
                    <td>
                      {a.width ? `${a.width}x${a.height} ` : ""}
                      {a.duration_seconds > 0 ? `${a.duration_seconds}s` : ""}
                    </td>
                    <td>{a.source_type} · {a.license_terms}</td>
                    <td>{a.commercial_use_allowed ? "Yes" : "No"}</td>
                    <td>
                      <span className={`badge ${a.rights_verified ? "ok" : "err"}`}>
                        {a.rights_verified ? "Verified" : "Blocked"}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

export function NarrationStudioPage({
  voices,
  pronunciations,
  narrations,
  scripts,
  activeProjectId,
  onRefresh,
  notify,
}: {
  voices: any[];
  pronunciations: any[];
  narrations: any[];
  scripts: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [title, setTitle] = useState("Episode Narration Take 1");
  const [text, setText] = useState("");
  const [voiceName, setVoiceName] = useState("");
  const [rate, setRate] = useState("0");
  const [offsetMs, setOffsetMs] = useState("0");
  const [busy, setBusy] = useState(false);

  const [term, setTerm] = useState("");
  const [phonetic, setPhonetic] = useState("");

  function loadFromScript(scriptId: string) {
    const sc = scripts.find((s) => String(s.id) === scriptId);
    if (!sc) return;
    const scenes: any[] = JSON.parse(sc.scenes_json || "[]");
    const combined = scenes.map((x) => x.narration).join(" ");
    setText(combined || sc.hook_text);
    setTitle(`${sc.title} — Narration`);
  }

  async function handleSynthesize(e: FormEvent) {
    e.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    try {
      const tr = await apiPost<any>("/narration/synthesize", {
        project_id: activeProjectId,
        title: title.trim() || "Narration Take",
        text: text.trim(),
        voice_name: voiceName,
        rate: Number(rate) || 0,
        sync_offset_ms: Number(offsetMs) || 0,
      });
      await onRefresh();
      notify(`Synthesized local narration "${tr.title}" (${tr.duration_seconds}s via ${tr.engine}).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "TTS synthesis failed", true);
    } finally {
      setBusy(false);
    }
  }

  async function handleUploadRecording(file: File | null) {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("title", `Personal Recording — ${file.name}`);
    fd.append("transcript_text", text);
    fd.append("sync_offset_ms", offsetMs);
    if (activeProjectId) fd.append("project_id", String(activeProjectId));
    try {
      await apiUpload("/narration/upload", fd);
      await onRefresh();
      notify("Imported personal voice recording into private D: recordings folder.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Recording import failed", true);
    }
  }

  async function handleAddPronunciation(e: FormEvent) {
    e.preventDefault();
    if (!term.trim() || !phonetic.trim()) return;
    try {
      await apiPost("/narration/pronunciations", {
        term: term.trim(),
        phonetic_replacement: phonetic.trim(),
      });
      setTerm("");
      setPhonetic("");
      await onRefresh();
      notify("Saved pronunciation rule.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save pronunciation", true);
    }
  }

  return (
    <div className="grid-2">
      <section className="card">
        <h2>Offline Local TTS &amp; Personal Recording Import</h2>
        <select onChange={(e) => loadFromScript(e.target.value)} defaultValue="">
          <option value="">Load narration text from saved Script...</option>
          {scripts.map((s) => (
            <option key={s.id} value={s.id}>#{s.id} {s.title}</option>
          ))}
        </select>
        <form onSubmit={handleSynthesize} style={{ marginTop: 10 }}>
          <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Track title" />
          <div className="row">
            <label>
              Local Voice (€0 Offline)
              <select value={voiceName} onChange={(e) => setVoiceName(e.target.value)}>
                <option value="">System Default Voice</option>
                {voices.map((v, idx) => (
                  <option key={idx} value={v.name}>
                    {v.name} ({v.culture})
                  </option>
                ))}
              </select>
            </label>
            <label>
              Speech Rate (-5..+5)
              <input type="number" min="-5" max="5" value={rate} onChange={(e) => setRate(e.target.value)} />
            </label>
            <label>
              Sync Offset (ms)
              <input type="number" value={offsetMs} onChange={(e) => setOffsetMs(e.target.value)} />
            </label>
          </div>
          <textarea
            placeholder="Spoken narration script..."
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <button type="submit" disabled={busy}>Synthesize Offline WAV Narration</button>
        </form>

        <h3>Or Import Personal Voice Recording (WAV/MP3/M4A)</h3>
        <input
          type="file"
          accept="audio/*"
          onChange={(e) => void handleUploadRecording(e.target.files?.[0] ?? null)}
        />
      </section>

      <section className="card">
        <h2>Pronunciation Dictionary &amp; Audio Preview</h2>
        <form onSubmit={handleAddPronunciation}>
          <div className="row">
            <input placeholder="Term (e.g. SQLite)" value={term} onChange={(e) => setTerm(e.target.value)} />
            <input placeholder="Spoken phonetic (e.g. sequel lite)" value={phonetic} onChange={(e) => setPhonetic(e.target.value)} />
          </div>
          <button type="submit" className="secondary">Save Pronunciation Rule</button>
        </form>
        {pronunciations.length > 0 && (
          <p className="muted">
            Active rules: {pronunciations.map((p) => `${p.term} → "${p.phonetic_replacement}"`).join(" · ")}
          </p>
        )}

        <h3>Narration Tracks ({narrations.length})</h3>
        <ul className="list">
          {narrations.length === 0 ? (
            <li className="muted">No narration tracks yet.</li>
          ) : (
            narrations.map((n) => (
              <li key={n.id}>
                <strong>#{n.id} {n.title}</strong> · {n.duration_seconds}s · {n.engine} ({n.voice_name})
                <audio
                  controls
                  style={{ width: "100%", marginTop: 6 }}
                  src={mediaStreamUrl(n.file_path)}
                />
              </li>
            ))
          )}
        </ul>
      </section>
    </div>
  );
}

export function VideoProductionPage({
  timelines,
  scripts,
  narrations,
  assets,
  activeProjectId,
  onRefresh,
  notify,
}: {
  timelines: any[];
  scripts: any[];
  narrations: any[];
  assets: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [name, setName] = useState("Master Episode Timeline");
  const [aspect, setAspect] = useState<"16:9" | "9:16">("16:9");
  const [preset, setPreset] = useState("youtube_720p_fast");
  const [narrationId, setNarrationId] = useState("");
  const [bgmAssetId, setBgmAssetId] = useState("");
  const [subtitles, setSubtitles] = useState(true);
  const [busy, setBusy] = useState(false);

  const [scenes, setScenes] = useState<any[]>([
    {
      scene_number: 1,
      duration_sec: 3.5,
      overlay_text: "1. Opening Evidence Hook",
      narration: "Why did this engineering design outperform expectations?",
      asset_id: "",
      crop_mode: "cover",
      transition: "fade",
    },
    {
      scene_number: 2,
      duration_sec: 3.5,
      overlay_text: "2. Core Mechanism & Takeaway",
      narration: "Here is what the verified test data actually reveals.",
      asset_id: "",
      crop_mode: "cover",
      transition: "fade",
    },
  ]);

  function importScenesFromScript(scriptId: string) {
    const sc = scripts.find((s) => String(s.id) === scriptId);
    if (!sc) return;
    const parsed: any[] = JSON.parse(sc.scenes_json || "[]");
    if (parsed.length > 0) {
      setScenes(
        parsed.map((item, idx) => ({
          scene_number: idx + 1,
          duration_sec: item.duration_sec ?? 4.0,
          overlay_text: item.overlay_text ?? `Scene ${idx + 1}`,
          narration: item.narration ?? "",
          asset_id: "",
          crop_mode: "cover",
          transition: item.transition ?? "fade",
        }))
      );
      setName(`${sc.title} — Timeline`);
    }
  }

  function addScene() {
    setScenes([
      ...scenes,
      {
        scene_number: scenes.length + 1,
        duration_sec: 3.5,
        overlay_text: `${scenes.length + 1}. New Beat`,
        narration: "Additional explanation beat.",
        asset_id: "",
        crop_mode: "cover",
        transition: "fade",
      },
    ]);
  }

  function updateScene(idx: number, patch: Record<string, any>) {
    setScenes(scenes.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  }

  async function handleCreateAndRender(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const tl = await apiPost<any>("/timelines", {
        project_id: activeProjectId,
        narration_id: narrationId ? Number(narrationId) : null,
        bgm_asset_id: bgmAssetId ? Number(bgmAssetId) : null,
        name: name.trim() || "Studio Timeline",
        aspect_ratio: aspect,
        export_preset: preset,
        subtitles_enabled: subtitles,
        scenes: scenes.map((s) => ({
          ...s,
          asset_id: s.asset_id ? Number(s.asset_id) : null,
          duration_sec: Number(s.duration_sec) || 3.5,
        })),
      });
      const rendered = await apiPost<any>(`/timelines/${tl.id}/render`, {});
      await onRefresh();
      const qa = JSON.parse(rendered.qa_report_json || "{}");
      notify(
        `Rendered "${rendered.name}" (${qa.width}x${qa.height}, ${qa.duration_seconds}s, decode_ok=${qa.full_decode_ok}, av_sync_ok=${qa.av_sync_ok}).`
      );
    } catch (err) {
      notify(err instanceof Error ? err.message : "Timeline render failed", true);
    } finally {
      setBusy(false);
    }
  }

  const visualAssets = assets.filter((a) => a.asset_type === "video" || a.asset_type === "image");
  const musicAssets = assets.filter((a) => a.asset_type === "music" || a.asset_type === "audio");
  const latestRendered = timelines.find((t) => t.output_video_path) ?? null;

  return (
    <>
      <div className="grid-2">
        <section className="card">
          <h2>FFmpeg Timeline Editor &amp; Renderer</h2>
          <select onChange={(e) => importScenesFromScript(e.target.value)} defaultValue="">
            <option value="">Import scene beats from saved Script...</option>
            {scripts.map((s) => (
              <option key={s.id} value={s.id}>#{s.id} {s.title}</option>
            ))}
          </select>

          <form onSubmit={handleCreateAndRender} style={{ marginTop: 10 }}>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Timeline name" />
            <div className="row">
              <label>
                Aspect Ratio
                <select value={aspect} onChange={(e) => setAspect(e.target.value as any)}>
                  <option value="16:9">16:9 Long-Form</option>
                  <option value="9:16">9:16 Vertical</option>
                </select>
              </label>
              <label>
                Export Preset
                <select value={preset} onChange={(e) => setPreset(e.target.value)}>
                  <option value="youtube_720p_fast">YouTube 720p Fast (1280x720)</option>
                  <option value="youtube_1080p">YouTube 1080p Full HD (1920x1080)</option>
                  <option value="shorts_1080x1920">Shorts HD (1080x1920)</option>
                  <option value="draft_preview">Fast Draft Preview (640x360)</option>
                </select>
              </label>
            </div>

            <div className="row">
              <label>
                Narration Track
                <select value={narrationId} onChange={(e) => setNarrationId(e.target.value)}>
                  <option value="">Silent / Scene Audio Only</option>
                  {narrations.map((n) => (
                    <option key={n.id} value={n.id}>#{n.id} {n.title} ({n.duration_seconds}s)</option>
                  ))}
                </select>
              </label>
              <label>
                Background Music
                <select value={bgmAssetId} onChange={(e) => setBgmAssetId(e.target.value)}>
                  <option value="">None</option>
                  {musicAssets.map((m) => (
                    <option key={m.id} value={m.id}>#{m.id} {m.asset_name}</option>
                  ))}
                </select>
              </label>
            </div>

            <label style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
              <input
                type="checkbox"
                checked={subtitles}
                onChange={(e) => setSubtitles(e.target.checked)}
              />
              Burn safe-margin captions &amp; generate synchronized .srt file
            </label>

            <h3>Timeline Scenes ({scenes.length})</h3>
            {scenes.map((sc, idx) => (
              <div
                key={idx}
                style={{
                  border: "1px solid #1e293b",
                  borderRadius: 8,
                  padding: 10,
                  display: "flex",
                  flexDirection: "column",
                  gap: 6,
                }}
              >
                <div className="row">
                  <input
                    value={sc.overlay_text}
                    onChange={(e) => updateScene(idx, { overlay_text: e.target.value })}
                    placeholder="Lower-third text overlay"
                  />
                  <input
                    type="number"
                    step="0.5"
                    min="1"
                    value={sc.duration_sec}
                    onChange={(e) => updateScene(idx, { duration_sec: e.target.value })}
                    title="Duration (s)"
                  />
                </div>
                <input
                  value={sc.narration}
                  onChange={(e) => updateScene(idx, { narration: e.target.value })}
                  placeholder="Spoken line / subtitle text"
                />
                <div className="row">
                  <select
                    value={sc.asset_id}
                    onChange={(e) => updateScene(idx, { asset_id: e.target.value })}
                  >
                    <option value="">Procedural Dark Studio Slate</option>
                    {visualAssets.map((a) => (
                      <option key={a.id} value={a.id}>#{a.id} {a.asset_name} ({a.asset_type})</option>
                    ))}
                  </select>
                  <select
                    value={sc.crop_mode}
                    onChange={(e) => updateScene(idx, { crop_mode: e.target.value })}
                  >
                    <option value="cover">Cover Crop</option>
                    <option value="contain_pad">Letterbox / Pad</option>
                    <option value="blur_pad">Blurred Backdrop Reframe</option>
                  </select>
                  <select
                    value={sc.transition}
                    onChange={(e) => updateScene(idx, { transition: e.target.value })}
                  >
                    <option value="fade">Cross-Fade</option>
                    <option value="none">Hard Cut</option>
                  </select>
                </div>
              </div>
            ))}

            <div className="row">
              <button type="button" className="secondary" onClick={addScene}>
                + Add Scene Beat
              </button>
              <button type="submit" disabled={busy}>
                {busy ? "Rendering with FFmpeg..." : "Render Master Video & Run QA"}
              </button>
            </div>
          </form>
        </section>

        <section className="card">
          <h2>Master Video Preview Player &amp; QA Report</h2>
          {latestRendered ? (
            <>
              <p>
                <strong>#{latestRendered.id} {latestRendered.name}</strong> ·{" "}
                <span className="badge ok">{latestRendered.status}</span>
              </p>
              <video
                key={latestRendered.output_video_path}
                className="media-player"
                controls
                src={mediaStreamUrl(latestRendered.output_video_path)}
              />
              <h3>Post-Render FFprobe &amp; Full-Decode QA</h3>
              <pre className="code-pre">
                {JSON.stringify(JSON.parse(latestRendered.qa_report_json || "{}"), null, 2)}
              </pre>
            </>
          ) : (
            <p className="muted">Render a timeline to preview the MP4 output and inspect decode QA.</p>
          )}
        </section>
      </div>
    </>
  );
}

export function ShortsFactoryPage({
  shorts,
  timelines,
  scripts,
  activeProjectId,
  onRefresh,
  notify,
}: {
  shorts: any[];
  timelines: any[];
  scripts: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const renderedTimelines = timelines.filter((t) => t.output_video_path);
  const [sourcePath, setSourcePath] = useState(renderedTimelines[0]?.output_video_path ?? "");
  const [candidates, setCandidates] = useState<any[]>([]);
  const [title, setTitle] = useState("Vertical Highlight Short #1");
  const [startSec, setStartSec] = useState("0");
  const [endSec, setEndSec] = useState("5");
  const [caption, setCaption] = useState("Why did this engineering design outperform expectations?");
  const [cropMode, setCropMode] = useState("blur_pad");
  const [busy, setBusy] = useState(false);

  async function handleDetectCandidates() {
    const src = sourcePath || renderedTimelines[0]?.output_video_path;
    if (!src) {
      notify("Render a long-form video or enter a local source path inside DATA_ROOT first.", true);
      return;
    }
    try {
      const cands = await apiPost<any[]>("/shorts/detect", {
        project_id: activeProjectId,
        source_video_path: src,
        script_id: scripts[0]?.id ?? null,
      });
      setSourcePath(src);
      setCandidates(cands);
      if (cands[0]) {
        setTitle(cands[0].title);
        setStartSec(String(cands[0].start_seconds));
        setEndSec(String(cands[0].end_seconds));
        setCaption(cands[0].transcript_excerpt);
      }
      notify(`Detected ${cands.length} candidate Shorts segment(s).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Candidate detection failed", true);
    }
  }

  async function handleRenderShort(e: FormEvent) {
    e.preventDefault();
    const src = sourcePath || renderedTimelines[0]?.output_video_path;
    if (!src) {
      notify("Select a rendered video source first.", true);
      return;
    }
    setBusy(true);
    try {
      const clip = await apiPost<any>("/shorts/render", {
        project_id: activeProjectId,
        source_video_path: src,
        title: title.trim() || "Vertical Short",
        start_seconds: Number(startSec) || 0,
        end_seconds: Math.max(1, Number(endSec) || 5),
        caption_text: caption,
        crop_mode: cropMode,
      });
      await onRefresh();
      notify(`Exported 9:16 Short "${clip.title}" (Hook Score: ${clip.hook_score}/100).`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Short export failed", true);
    } finally {
      setBusy(false);
    }
  }

  const latestShort = shorts[0] ?? null;

  return (
    <div className="grid-2">
      <section className="card">
        <h2>9:16 Shorts Detector &amp; Vertical Exporter</h2>
        <label>
          Source Long-Form Render
          <select value={sourcePath} onChange={(e) => setSourcePath(e.target.value)}>
            <option value="">Select rendered video...</option>
            {renderedTimelines.map((t) => (
              <option key={t.id} value={t.output_video_path}>
                #{t.id} {t.name}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="secondary"
          style={{ marginTop: 8, width: "100%" }}
          onClick={() => void handleDetectCandidates()}
        >
          Auto-Detect High-Hook Segments
        </button>

        {candidates.length > 0 && (
          <ul className="list">
            {candidates.map((c, idx) => (
              <li key={idx}>
                <strong>{c.title}</strong> ({c.start_seconds}s – {c.end_seconds}s) ·{" "}
                <span className="badge cyan">Hook {c.hook_score}/100</span>
                <div className="muted">{c.interest_reason}</div>
              </li>
            ))}
          </ul>
        )}

        <form onSubmit={handleRenderShort} style={{ marginTop: 12 }}>
          <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Short title" />
          <div className="row">
            <label>
              Start (s)
              <input type="number" step="0.5" value={startSec} onChange={(e) => setStartSec(e.target.value)} />
            </label>
            <label>
              End (s)
              <input type="number" step="0.5" value={endSec} onChange={(e) => setEndSec(e.target.value)} />
            </label>
            <label>
              9:16 Reframe Mode
              <select value={cropMode} onChange={(e) => setCropMode(e.target.value)}>
                <option value="blur_pad">Blurred 9:16 Backdrop + Crisp Center</option>
                <option value="center">Full-Bleed Center Crop</option>
                <option value="top_focus">Top-Focused Vertical Crop</option>
              </select>
            </label>
          </div>
          <input
            value={caption}
            onChange={(e) => setCaption(e.target.value)}
            placeholder="Burned safe-margin subtitle caption"
          />
          <button type="submit" disabled={busy}>
            {busy ? "Rendering 9:16 Short..." : "Export 9:16 YouTube Short"}
          </button>
        </form>
      </section>

      <section className="card">
        <h2>Vertical Shorts Preview ({shorts.length})</h2>
        {latestShort ? (
          <>
            <p>
              <strong>#{latestShort.id} {latestShort.title}</strong> ·{" "}
              <span className="badge cyan">Hook Score: {latestShort.hook_score}/100</span>
            </p>
            <video
              key={latestShort.output_video_path}
              className="media-player"
              style={{ maxWidth: 260 }}
              controls
              src={mediaStreamUrl(latestShort.output_video_path)}
            />
            <div className="muted" style={{ marginTop: 8 }}>{latestShort.interest_reason}</div>
          </>
        ) : (
          <p className="muted">Export a Short to preview vertical framing and captions.</p>
        )}
      </section>
    </div>
  );
}

export function ThumbnailStudioPage({
  thumbnails,
  assets,
  activeProjectId,
  onRefresh,
  notify,
}: {
  thumbnails: any[];
  assets: any[];
  activeProjectId: number | null;
  onRefresh: () => Promise<void>;
  notify: (msg: string, isErr?: boolean) => void;
}) {
  const [headline, setHeadline] = useState("WHY IT NEVER FAILED");
  const [subheadline, setSubheadline] = useState("EVIDENCE-BASED BREAKDOWN");
  const [template, setTemplate] = useState("high_contrast_split");
  const [accent, setAccent] = useState("#38bdf8");
  const [bgAssetId, setBgAssetId] = useState("");
  const [cropFocus, setCropFocus] = useState("center");

  const imageAssets = assets.filter((a) => a.asset_type === "image");

  async function handleRender(e: FormEvent) {
    e.preventDefault();
    if (!headline.trim()) return;
    try {
      const th = await apiPost<any>("/thumbnails/render", {
        project_id: activeProjectId,
        headline_text: headline.trim(),
        subheadline_text: subheadline.trim(),
        template_name: template,
        accent_color: accent,
        background_asset_id: bgAssetId ? Number(bgAssetId) : null,
        crop_focus: cropFocus,
      });
      await onRefresh();
      notify(`Exported 1280x720 thumbnail "${th.headline_text}".`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Thumbnail export failed", true);
    }
  }

  const latest = thumbnails[0] ?? null;

  return (
    <div className="grid-2">
      <section className="card">
        <h2>Original 1280×720 Thumbnail Designer</h2>
        <form onSubmit={handleRender}>
          <label>
            Bold Headline (≤ 5 words recommended for mobile)
            <input value={headline} onChange={(e) => setHeadline(e.target.value)} />
          </label>
          <label>
            Subheadline / Proof Callout
            <input value={subheadline} onChange={(e) => setSubheadline(e.target.value)} />
          </label>
          <div className="row">
            <label>
              Studio Template
              <select value={template} onChange={(e) => setTemplate(e.target.value)}>
                <option value="high_contrast_split">High-Contrast Diagonal Split</option>
                <option value="cinematic_badge">Cinematic Lower-Gradient + Badge</option>
                <option value="bold_headline">Left Accent Bar + Bold Poster</option>
                <option value="minimal_focus">Minimal Framed Focus</option>
              </select>
            </label>
            <label>
              Brand Accent Hex
              <input value={accent} onChange={(e) => setAccent(e.target.value)} />
            </label>
          </div>
          <div className="row">
            <label>
              Background Image Asset (Optional)
              <select value={bgAssetId} onChange={(e) => setBgAssetId(e.target.value)}>
                <option value="">Procedural Dark Gradient</option>
                {imageAssets.map((img) => (
                  <option key={img.id} value={img.id}>#{img.id} {img.asset_name}</option>
                ))}
              </select>
            </label>
            <label>
              Crop Focus
              <select value={cropFocus} onChange={(e) => setCropFocus(e.target.value)}>
                <option value="center">Center</option>
                <option value="left">Left Subject</option>
                <option value="right">Right Subject</option>
              </select>
            </label>
          </div>
          <button type="submit">Render &amp; Export 1280×720 PNG</button>
        </form>
      </section>

      <section className="card">
        <h2>Thumbnail Preview ({thumbnails.length})</h2>
        {latest ? (
          <>
            <p>
              <strong>#{latest.id} {latest.headline_text}</strong> ({latest.width}×{latest.height})
            </p>
            <img
              key={latest.output_image_path}
              className="thumb-preview"
              src={mediaStreamUrl(latest.output_image_path)}
              alt={latest.headline_text}
            />
          </>
        ) : (
          <p className="muted">Render a thumbnail to preview it at 16:9 scale.</p>
        )}
      </section>
    </div>
  );
}
