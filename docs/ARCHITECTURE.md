# AI Video Studio — System Architecture

AI Video Studio is an independent, modular, local-first YouTube production platform engineered for a **€0/month additional budget** on Windows hardware without requiring a discrete CUDA GPU or paid cloud APIs.

---

## 1. Design Principles

1. **Complete Independence:** Standalone codebase, database, storage, and Git history with zero ties to any unrelated project.
2. **Storage Isolation:** Source code, tests, schemas, docs, and small reusable presets live in Git (`D:\ai-video-studio`). Heavy media, private voice recordings, renders, temp frames, SQLite databases, and AI model caches live outside Git (`D:\ai-video-studio-data`).
3. **Modular & Replaceable Boundaries:** Every domain (intelligence, reference analysis, voice, editing, publishing, analytics) exposes clean Python interfaces so individual engines can be upgraded or swapped without redesigning the core.
4. **Zero-Cost Local-First Defaults:** Uses FFmpeg/FFprobe, SQLite, PySceneDetect, MoviePy, Pillow, and CPU `int8` `faster-whisper` locally. Semantic AI defaults to interactive Antigravity workflows (`AI_PROVIDER=manual`); no paid API or billing is ever enabled automatically.
5. **Human-in-the-Loop Governance:** Automatic video publication is disabled by code invariant (`ALLOW_AUTO_PUBLISH=false`, enforced by `Settings` and `PublishApprovalGate`).

---

## 2. Repository Layout

```text
D:\ai-video-studio\
├── .agents/skills/video-reference-analyzer/   # Workspace copy of Antigravity skill (synced with global install)
├── frontend/                                  # React 19 + TypeScript + Vite 6 dashboard
├── backend/                                   # FastAPI + Uvicorn REST API, lifespan init, structured logging
├── config/                                    # Typed Pydantic Settings & D: storage/cache routing
├── database/                                  # SQLAlchemy 2.x SQLite ORM (projects, resumable jobs, asset rights, publish approvals)
├── video-reference-analyzer/                  # Reusable Python module (`video_reference_analyzer`) + saved reports/recipes/presets
│   ├── src/video_reference_analyzer/          # inspect_source, extract_metadata, sample_frames, transcribe, validate_edit_plan
│   ├── reports/                               # Drop-in folder for transferred analysis reports
│   ├── recipes/                               # Drop-in folder for editing recipes & style guides
│   └── presets/                               # Drop-in folder for long-form & Shorts JSON presets
├── intelligence/                              # Niche discovery, research & replaceable AI provider boundary
├── content/                                   # Original scripts, hooks & storyboards (milestone expansion)
├── editor/                                    # Deterministic JSON EDL -> FFmpeg / MoviePy renderer (milestone expansion)
├── voice/                                     # Optional CPU TTS interface + personal voice recording ingestion
├── media/                                     # Rights-cleared asset provenance registry & thumbnails (milestone expansion)
├── shorts/                                    # Standalone 9:16 Shorts derivation & safe-margin captions (milestone expansion)
├── publishing/                                # Metadata packaging + mandatory PublishApprovalGate
├── analytics/                                 # YouTube performance & retention feedback loop (milestone expansion)
├── tests/                                     # Automated pytest verification suite (synthetic media only)
└── docs/                                      # Audit, setup, architecture, installation, Git workflow & security docs
```

> **Packaging Note:** Because Python module identifiers cannot contain hyphens, the repository keeps the top-level `video-reference-analyzer/` directory and exposes the importable `video_reference_analyzer` package from `video-reference-analyzer/src/video_reference_analyzer/` via `[tool.setuptools.package-dir]` in `pyproject.toml`.

---

## 3. Private Data Layout (Outside Git)

```text
D:\ai-video-studio-data\
├── media-sources/       # Uploaded reference clips, licensed B-roll, stock assets
├── recordings/          # Personal creator voice recordings (private)
├── renders/             # Generated 16:9 long-form videos, 9:16 Shorts, audio, thumbnails
├── temp/                # Resumable job scratch files, extracted frames, backend logs
├── models/              # Local AI caches (HF_HOME, faster-whisper CTranslate2, optional Piper TTS)
└── db/                  # Local SQLite database (ai_video_studio.db, WAL mode)
```

---

## 4. Core Data Model (SQLite)

- **`projects`**: Tracks standalone video initiatives (`name`, `niche`, `target_format`, `status`, `notes`).
- **`processing_jobs`**: Resumable pipeline jobs (`project_id`, `job_type`, `status`, `stage`, `progress_pct`, `checkpoint_json`, `error_message`) so long CPU operations can checkpoint and resume safely.
- **`asset_rights_records`**: Provenance and licensing ledger (`source_type`, `source_reference`, `license_terms`, `rights_verified`) ensuring no unlicensed reference media enters renders.
- **`publish_approvals`**: Explicit human sign-off ledger required before any publishing handoff.

---

## 5. Planned 21-Stage Workflow Roadmap

The modular architecture supports incremental delivery across all target capabilities:
1. AI-driven niche discovery & demand research (`intelligence/`)
2. Competitor & content-gap analysis (`intelligence/` + `video-reference-analyzer/`)
3. Topic scoring & original video ideas (`intelligence/` + `content/`)
4. Original scripts, hooks & scene storyboards (`content/`)
5. Rights-cleared media sourcing & provenance (`media/` + `database/`)
6. Video reference analysis & reusable recipes (`video-reference-analyzer/`)
7. AI narration (optional local CPU TTS) & personal voice recordings (`voice/`)
8. Deterministic 16:9 long-form & 9:16 Shorts editing (`editor/` + `shorts/`)
9. Automatic local subtitles (`faster-whisper` CPU `int8`) & thumbnail generation (`media/`)
10. Automated QA checks, metadata packaging & human-approved publishing (`publishing/`)
11. YouTube performance analytics & continuous feedback loop (`analytics/`)
