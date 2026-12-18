# AI Video Studio

An independent, modular, local-first AI-assisted YouTube production studio engineered for a **€0/month additional budget** on standard Windows hardware.

---

## Project Purpose

AI Video Studio discovers promising YouTube niches through structured evidence and anti-leakage historical backtesting—without assuming a pre-selected niche—and executes the end-to-end production workflow for original long-form videos (`16:9`) and YouTube Shorts (`9:16`), while enforcing **mandatory human review and publish approval** at every release gate.

This repository (`D:\ai-video-studio`, remote `https://github.com/chanelyoutube611-prog/you-tube-video-bot.git`) is completely independent and has no connection to any unrelated software or project.

---

## Verified Capabilities (`v1.0.0`)

### 1. 16-Page Dark Cinematic Studio Frontend (`frontend/`)
1. **Overview Dashboard:** Real-time SQLite project/render telemetry, 16-stage workflow tracker, storage & budget snapshots, and quick project creation.
2. **Opportunity Radar:** Evidence-based 9-factor niche & outlier discovery (`views/channel_median` is treated as a discovery signal, never proof of profitability) with confidence and missing-data disclosures.
3. **Historical Backtesting Dashboard:** Point-in-time (`PointInTimeFeatureRow`) walk-forward and chronological split evaluation comparing Opportunity Radar against Random and Simple Views/Median baselines (`Precision@K`, `Recall@K`, `NDCG@K`, `Spearman`, `FPR`, stability, and weight sensitivity), clearly separating labelled synthetic benchmarks from user-imported CSV/JSON historical snapshots.
4. **Research Workspace:** Topic queries, source credibility scoring, extracted factual claims, verification tracking, and citation management.
5. **Script Studio:** 5 storytelling structures, original hooks, scene-by-scene scripts with visual/B-roll directions, manual editing, and deterministic Script Doctor scoring.
6. **Video Reference Analyzer:** Integrated `video_reference_analyzer` Python package + Antigravity skill supporting uploaded local videos and public reference metadata, `PySceneDetect` shot detection, `faster-whisper` CPU `int8` transcripts, timestamped Markdown reports, and JSON recipes.
7. **Video Production Studio:** Multi-scene `16:9` and `9:16` timeline builder, lower-third & safe-margin Pillow RGBA overlays, narration + background music mixing, FFmpeg Quick Sync (`h264_qsv`) / `libx264` rendering, job cancellation, post-render `ffprobe` + full-frame decode + A/V sync QA, and HTML5 video preview.
8. **AI Narration Studio:** Zero-cost offline Windows SAPI (`System.Speech`) WAV synthesis, personal voice recording upload, custom pronunciation dictionary, `.srt` caption generation, and live audio preview.
9. **Shorts Factory:** Candidate segment detection, hook scoring, `9:16` vertical reframing (`blur_pad`, `center`, `top_focus`), safe-margin captions, and standalone MP4 + `.srt` export.
10. **Thumbnail Studio:** 4 deterministic `1280x720` Pillow brand templates (`high_contrast_split`, `minimal_authority`, `curiosity_spotlight`, `comparison_versus`) with instant PNG preview.
11. **Asset Library:** Provenance & licensing ledger (`commercial_use_allowed`, attribution, restrictions) blocking uncleared reference footage from entering renders.
12. **Publishing Center:** YouTube SEO metadata validation, package manifest builder, OAuth client-secret status check, and mandatory **Human Publish Approval Gate** (`ALLOW_AUTO_PUBLISH=false` invariant).
13. **YouTube Analytics:** Channel performance snapshots, Long-Form vs. Shorts comparison, and topic leaderboard with local SQLite caching.
14. **AI Agents Control Center:** 13 logical specialist agent roles routed across deterministic Python (`0` units), local CPU (`0` units), and budget-guarded AI tiers with SHA-256 deduplication caching.
15. **Resource & Usage Monitor:** Live CPU/RAM/disk telemetry, Google AI Pro 200-unit monthly budget tracking (estimated vs. actual recorded separately, 80% warning, 100% hard-stop), optional Google Colab batch `.ipynb` export, and user-controlled archival sync (`local_mirror` / `google_drive`).
16. **System Health & Settings:** Runtime dependency doctor (`ffmpeg`, `ffprobe`, Windows SAPI, Quick Sync, skill SHA-256 parity) and online SQLite WAL backup/restore.

---

## Architecture & Storage Isolation

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) for the full 23-table SQLite schema and module boundaries.

| Location | Purpose | Version Controlled? |
| :--- | :--- | :--- |
| `D:\ai-video-studio\` | Application source code, tests, docs, `.agents/skills/`, config templates, small presets | **Yes** (`main` branch) |
| `D:\ai-video-studio-data\` | Uploaded footage, personal voice recordings, renders, temp frames, AI model caches, SQLite DB & backups | **No (Strictly Outside Git)** |

---

## Installation

See [docs/INSTALLATION.md](docs/INSTALLATION.md) for full Windows setup details.

```powershell
Set-Location "D:\ai-video-studio"
py -3.12 -m venv .venv
& "D:\ai-video-studio\.venv\Scripts\python.exe" -m pip install -e ".[dev]"

Set-Location "D:\ai-video-studio\frontend"
& npm.cmd install
```

---

## Running Frontend & Backend

**Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`):**
```powershell
Set-Location "D:\ai-video-studio"
& "D:\ai-video-studio\.venv\Scripts\uvicorn.exe" backend.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — Vite + React Studio UI (`http://127.0.0.1:5173`):**
```powershell
Set-Location "D:\ai-video-studio\frontend"
& npm.cmd run dev
```

Open **`http://127.0.0.1:5173`** in your browser.

---

## Testing

```powershell
# Full Python test suite (61 tests: API, 23-table DB, skill parity, rendering, Shorts, thumbnails, backtest, budget, security)
Set-Location "D:\ai-video-studio"
& "D:\ai-video-studio\.venv\Scripts\pytest.exe" -v

# Frontend TypeScript check, navigation/workflow tests, and production bundle build
Set-Location "D:\ai-video-studio\frontend"
& npm.cmd run typecheck
& npm.cmd test
& npm.cmd run build
```

---

## Current Limitations

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) for full details:
- **Zero Paid APIs:** Google AI Pro covers interactive Antigravity usage and does not grant unlimited standalone Gemini Developer API quota (`AI_PROVIDER=manual` default; billing is never enabled).
- **Interactive Cloud GPU & Unconnected Drive:** Google Colab (reported 96 GB GPU) is an interactive notebook runtime with session timeouts (integrated via exported batch `.ipynb` notebooks, not assumed to be an always-on server). Google Drive OAuth / Drive for Desktop is not pre-connected on this machine (`local_mirror` archival works offline immediately).
- **Hardware Profile:** Intel Core i7-1185G7 + 16 GB RAM + Intel Iris Xe (no NVIDIA CUDA). Local transcription uses `faster-whisper` CPU `int8`, and offline TTS uses built-in Windows SAPI (`piper-tts` optional).
- **Pending Manual File Transfers:** Six historical files from the previous laptop (`video_reference_analysis_kgycqNmuw30.md`, `video_reference_analysis_w2prXlnrCA8.md`, `hybrid-editing-recipe.json`, `editing-style-guide.md`, `long-form-preset.json`, `shorts-preset.json`) await manual transfer per [docs/RESOURCE_TRANSFER_CHECKLIST.md](docs/RESOURCE_TRANSFER_CHECKLIST.md).

---

## Documentation Index

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Modular system architecture, 16-stage workflow & storage isolation
- [docs/IMPLEMENTATION_REPORT.md](docs/IMPLEMENTATION_REPORT.md) — Complete engineering report across backend, frontend, agents, rendering & backtesting
- [docs/API_REFERENCE.md](docs/API_REFERENCE.md) — REST API endpoint catalog
- [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) — 23-table SQLite WAL schema & safe migrations
- [docs/VIDEO_PIPELINE.md](docs/VIDEO_PIPELINE.md) — FFmpeg `16:9` & `9:16` rendering, Windows SAPI narration, Shorts & QA verification
- [docs/OPPORTUNITY_RADAR.md](docs/OPPORTUNITY_RADAR.md) — 9-factor niche discovery & confidence scoring methodology
- [docs/OPPORTUNITY_RADAR_BACKTEST_REPORT.md](docs/OPPORTUNITY_RADAR_BACKTEST_REPORT.md) — Anti-leakage historical backtesting methodology, baselines & reproducible results
- [docs/GOOGLE_AI_PRO_OPTIMIZATION.md](docs/GOOGLE_AI_PRO_OPTIMIZATION.md) — 200-unit budget guardrails, 13 logical agents, Colab batch export & archival sync
- [docs/PROVENANCE_AND_LICENSING.md](docs/PROVENANCE_AND_LICENSING.md) — Copyright governance, asset rights ledger & human approval gate
- [docs/SECURITY.md](docs/SECURITY.md) — Path traversal defense, safe subprocess execution, zero-PII & secret protection
- [docs/TEST_REPORT.md](docs/TEST_REPORT.md) — Automated test suite, real FFmpeg render telemetry & live UI verification results
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md) — End-to-end operator guide for all 16 Studio pages
- [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) — Hardware, platform access, quota & external credential boundaries
- [docs/PREINSTALLATION_AUDIT.md](docs/PREINSTALLATION_AUDIT.md) — Hardware, software & compatibility audit
- [docs/ENVIRONMENT_SETUP_REPORT.md](docs/ENVIRONMENT_SETUP_REPORT.md) — Toolchain versions & baseline verification
- [docs/INSTALLATION.md](docs/INSTALLATION.md) — Windows installation & environment configuration
- [docs/GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md) — Public repository hygiene & Git workflow
- [docs/GITHUB_PROJECT_RESEARCH.md](docs/GITHUB_PROJECT_RESEARCH.md) — Technical evaluation of open-source video automation references
- [docs/RESOURCE_TRANSFER_CHECKLIST.md](docs/RESOURCE_TRANSFER_CHECKLIST.md) — Checklist for transferring 6 historical reports/presets
