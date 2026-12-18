# AI Video Studio

An independent, modular, local-first AI-assisted YouTube production platform designed for a **€0/month additional budget** on standard Windows hardware.

---

## Project Purpose

AI Video Studio is built to discover high-potential YouTube niches through structured research and evidence—without assuming a pre-selected niche—and streamline end-to-end production of original long-form videos (16:9) and YouTube Shorts (9:16), while keeping **human review and explicit publish approval mandatory** at every release gate.

This repository is completely independent and has no connection to any unrelated project.

---

## Main Capabilities (Foundation & Roadmap)

### Implemented Foundation (`v0.1.0`)
- **FastAPI Backend (`backend/`):** Health diagnostics, project & resumable job CRUD, reference source access assessment, and JSON Edit Plan (EDL) schema & copyright validation.
- **React + TypeScript Dashboard (`frontend/`):** Live backend health, storage/governance overview, project & resumable job manager, and video reference URL inspector.
- **SQLite Persistence (`database/`):** WAL-mode SQLite schema on `D:\ai-video-studio-data\db\` for projects, resumable processing jobs with checkpoints, asset rights provenance, and human publish approvals.
- **Integrated `video-reference-analyzer` Module & Skill:** Reusable Python interface (`video_reference_analyzer`) implementing `inspect_source`, `extract_metadata` (`ffprobe`), `sample_frames` (`ffmpeg`), `transcribe` (`faster-whisper` CPU `int8`), and `validate_edit_plan` (`edit-plan.schema.json`), synced with the Antigravity skill in `.agents/skills/video-reference-analyzer/`.
- **Governance Guardrails (`config/`, `intelligence/`, `publishing/`):** Zero-cost defaults (`AI_PROVIDER=manual`), hard-blocked automatic publishing (`ALLOW_AUTO_PUBLISH=false`), and strict `.gitignore` protection for this public repository.

### Planned 21-Stage Workflow Roadmap
1. AI-driven niche discovery, audience demand research, and competitor/content-gap analysis (`intelligence/`)
2. Topic discovery/scoring, original video ideas, scripts, hooks, and storyboards (`content/`)
3. Video reference analysis, reusable recipes, and format presets (`video-reference-analyzer/`)
4. Rights-cleared media sourcing and thumbnail generation (`media/`)
5. Optional local CPU AI narration (`piper-tts`) and personal voice recordings (`voice/`)
6. Deterministic 16:9 long-form and 9:16 Shorts rendering with automatic local subtitles (`editor/`, `shorts/`)
7. Quality assurance checks, metadata packaging, and human-approved publishing (`publishing/`)
8. YouTube performance analytics and data-driven iteration (`analytics/`)

---

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete module map, SQLite data model, and private storage separation.

| Location | Purpose | Version Controlled? |
| :--- | :--- | :--- |
| `D:\ai-video-studio\` | Source code, tests, docs, `.agents/skills/`, config templates, small presets | **Yes** (`main` branch) |
| `D:\ai-video-studio-data\` | Uploaded footage, personal voice recordings, renders, temp frames, AI model caches, SQLite DB | **No (Strictly Outside Git)** |

---

## Installation

See [docs/INSTALLATION.md](docs/INSTALLATION.md) for full Windows setup instructions.

Quick summary:
```powershell
cd D:\ai-video-studio
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

cd D:\ai-video-studio\frontend
npm.cmd install
```

---

## Running Frontend & Backend

**Backend (FastAPI on `http://127.0.0.1:8000`):**
```powershell
cd D:\ai-video-studio
.\.venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Frontend (Vite + React on `http://127.0.0.1:5173`):**
```powershell
cd D:\ai-video-studio\frontend
npm.cmd run dev
```

---

## Storage Configuration

Copy `.env.example` to `.env` (never committed) if you want custom paths. By default, all heavy directories and HuggingFace/Whisper model caches route to `D:\ai-video-studio-data\`:

- `D:\ai-video-studio-data\media-sources`
- `D:\ai-video-studio-data\recordings`
- `D:\ai-video-studio-data\renders`
- `D:\ai-video-studio-data\temp`
- `D:\ai-video-studio-data\models` (`huggingface/`, `whisper/`, `tts/`)
- `D:\ai-video-studio-data\db\ai_video_studio.db`

---

## Testing

```powershell
# Backend, skill integrity, .gitignore protection, synthetic FFmpeg/FFprobe suite
cd D:\ai-video-studio
.\.venv\Scripts\pytest.exe

# Frontend TypeScript check & production build
cd D:\ai-video-studio\frontend
npm.cmd run build
```

---

## Current Limitations

- **Zero Paid APIs:** Google AI Pro covers interactive Antigravity usage and does not include unlimited standalone Gemini API quota. Backend intelligence defaults to interactive Antigravity workflows (`AI_PROVIDER=manual`).
- **CPU-Only Local AI:** Target machine has Intel Iris Xe (no NVIDIA CUDA). `faster-whisper` runs on CPU `int8` (`base`/`small` models recommended), and local TTS (`piper-tts`) is optional (`pip install -e ".[voice]"`).
- **Platform Access Controls:** Instagram, Facebook, and restricted YouTube links cannot be scraped or bypassed; authorized metadata/exports or user-uploaded files are required.
- **Pending Transfers:** Prior reference reports (`video_reference_analysis_kgycqNmuw30.md`, `video_reference_analysis_w2prXlnrCA8.md`) and presets (`hybrid-editing-recipe.json`, `long-form-preset.json`, `shorts-preset.json`, `editing-style-guide.md`) still need to be transferred into `video-reference-analyzer/`.

---

## Documentation Index

- [docs/PREINSTALLATION_AUDIT.md](docs/PREINSTALLATION_AUDIT.md) — Hardware, software, compatibility & disk audit
- [docs/ENVIRONMENT_SETUP_REPORT.md](docs/ENVIRONMENT_SETUP_REPORT.md) — Installed versions, verification results & remaining actions
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Modular system architecture & storage boundaries
- [docs/INSTALLATION.md](docs/INSTALLATION.md) — Setup, runtime & testing instructions
- [docs/GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md) — Branching, public repo hygiene & GitHub Desktop notes
- [docs/SECURITY.md](docs/SECURITY.md) — Secret protection, copyright provenance & publish approval governance
- [docs/GITHUB_PROJECT_RESEARCH.md](docs/GITHUB_PROJECT_RESEARCH.md) — Technical evaluation & ranking of open-source references
- [docs/RESOURCE_TRANSFER_CHECKLIST.md](docs/RESOURCE_TRANSFER_CHECKLIST.md) — Checklist for transferring 6 missing reports/presets
- [docs/GOOGLE_AI_PRO_OPTIMIZATION.md](docs/GOOGLE_AI_PRO_OPTIMIZATION.md) — Verified vs. reported Google AI Pro benefits, 200-unit budget & 13-role agent orchestration
