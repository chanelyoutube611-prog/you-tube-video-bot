# AI Video Studio — User Guide

## 1. Launching the Studio Locally (Windows PowerShell)

Open two PowerShell terminals:

**Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`):**
```powershell
cd D:\ai-video-studio
.\.venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — React Cinematic Studio (`http://127.0.0.1:5173`):**
```powershell
cd D:\ai-video-studio\frontend
npm.cmd run dev
```

Open **`http://127.0.0.1:5173`** in your browser.

---

## 2. Complete 16-Workspace Studio Walkthrough

1. **Overview Dashboard:** Create your project, select it in the top bar, and track live database counters across all 16 workflow stages.
2. **Opportunity Radar:** Enter observed competitor video views, channel median views, video age, subscriber counts, and saturation to rank niches and save topics.
3. **Historical Backtesting:** Generate the labelled synthetic benchmark or import real historical CSV snapshots to run Walk-Forward / Time-Split evaluations.
4. **Research Workspace:** Record primary sources with credibility scores and verify factual claims before scripting.
5. **Script Studio:** Generate an original structured script (`long_form` or `shorts`), review its Script Doctor quality score, and edit hooks/scenes manually.
6. **Video Reference Analyzer:** Check platform access boundaries for URLs or upload an authorized local video to extract `PySceneDetect` cuts, a Pillow contact sheet, generalized editing recipes, and an original blueprint.
7. **Asset Library:** Upload rights-verified video/image/audio files or generate self-owned procedural B-roll clips and ambient music beds.
8. **AI Narration Studio:** Add phonetic rules (e.g., `SQLite` → `sequel lite`), synthesize zero-cost offline WAV voiceovers via Windows SAPI, or import personal voice recordings.
9. **Video Production Studio:** Import scenes from your script, attach visual assets, narration, and BGM, enable burned captions + `.srt` output, render via FFmpeg, and preview in the built-in HTML5 player alongside the FFprobe/full-decode QA report.
10. **Shorts Factory:** Auto-detect high-hook segments from your rendered video and export vertical `9:16` Shorts (`blur_pad`, `center`, or `top_focus`).
11. **Thumbnail Studio:** Render original `1280x720` PNG thumbnails across 4 high-contrast templates.
12. **Publishing Center:** Package validated YouTube metadata, video, thumbnail, and `.srt` manifest, then perform mandatory human reviewer sign-off (`PublishApprovalGate`).
13. **YouTube Analytics:** Log channel snapshots to compare Long-Form vs. Shorts performance and top topics.
14. **AI Agents Control Center:** Execute any of the 13 specialist roles with SHA-256 deduplication caching.
15. **Resource & Usage Monitor:** Manage your 200-unit monthly AI budget, export optional Colab GPU batch notebooks, and run user-approved archival sync.
16. **System Health & Settings:** Inspect Environment Doctor diagnostics, cancel running jobs, and create/restore online WAL-safe SQLite backups.
17. **Prompt Studio (`v1.1`):** Browse and customize 21 YouTube prompt categories with live `{{niche}}` / `{{target_audience}}` / `{{video_length}}` / `{{tone}}` / `{{language}}` / `{{platform}}` substitution, restore past versions, run 10-stage editable production chains, export prompts for Antigravity/Claude/Codex/Gemini/Local models, manage CPU `int8` Whisper downloads, and import transferred reference presets.
