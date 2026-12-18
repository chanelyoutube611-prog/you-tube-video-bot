# AI Video Studio — System Architecture

AI Video Studio is an independent, modular, local-first YouTube production studio engineered for a **€0/month additional budget** on Windows 10 hardware (`Intel Core i7-1185G7`, `16 GB RAM`, `Intel Iris Xe`) without requiring NVIDIA CUDA or paid cloud APIs.

---

## 1. Design Principles

1. **Complete Independence:** Standalone codebase, SQLite database, private storage tree, and Git history with zero ties to any unrelated project.
2. **Strict Storage Isolation:** Source code, tests, schemas, docs, and small reusable presets live in Git (`D:\ai-video-studio`). Heavy media, private voice recordings, rendered videos, thumbnails, temporary scene clips, SQLite databases, backups, and AI model caches live outside Git (`D:\ai-video-studio-data`).
3. **Modular & Replaceable Boundaries:** Every domain (`intelligence`, `content`, `video_reference_analyzer`, `voice`, `media`, `editor`, `shorts`, `publishing`, `analytics`) exposes clean Python service interfaces so engines can be swapped without redesigning the database or UI.
4. **Zero-Cost Local-First Defaults:** Uses FFmpeg/FFprobe (`h264_qsv` / `libx264`), SQLite WAL, PySceneDetect, Pillow, Windows SAPI offline TTS, and CPU `int8` `faster-whisper` locally. Semantic AI defaults to interactive Antigravity workflows (`AI_PROVIDER=manual`) governed by a 200-unit monthly budget guard; paid billing is never enabled.
5. **Human-in-the-Loop Governance:** Automatic video publication is disabled by code invariant (`ALLOW_AUTO_PUBLISH=false`, enforced in both `config/settings.py` and `publishing/gate.py`).

---

## 2. Repository Layout (`D:\ai-video-studio`)

```text
D:\ai-video-studio\
├── .agents/skills/video-reference-analyzer/   # Workspace copy of Antigravity skill (SHA-256 synced with global install)
├── frontend/                                  # 16-page dark cinematic React 19 + TypeScript + Vite 6 application
│   ├── src/navigation.ts                      # 16 Studio routes & 16 production workflow stages
│   ├── src/api.ts                             # Typed REST client for FastAPI backend
│   ├── src/components/Charts.tsx              # Pure-SVG score bars, radar charts & comparison visuals
│   └── src/pages/                             # DiscoveryPages, ProductionPages & OperationsPages
├── backend/                                   # FastAPI + Uvicorn REST API, Pydantic schemas, lifespan init, safe media streamer
├── config/                                    # Typed Settings, WinGet PATH hydration, runtime Doctor & Colab notebook exporter
├── database/                                  # SQLAlchemy 2.x 23-table SQLite WAL ORM, additive migrations & online backup/restore
├── intelligence/                              # 9-factor Opportunity Radar, anti-leakage Backtesting, 200-unit Budget & 13 Agents
├── content/                                   # 5-structure Script Studio generator, scene storyboards & Script Doctor rubric
├── video-reference-analyzer/                  # Reusable Python package (`video_reference_analyzer`) + saved reports/recipes/presets
│   ├── src/video_reference_analyzer/          # inspect_source, extract_metadata, sample_frames, transcribe, analyze, validate_edit_plan
│   ├── reports/                               # Saved & transferred timestamped Markdown analysis reports
│   ├── recipes/                               # Reusable JSON editing recipes & style guides
│   └── presets/                               # Long-form (16:9) & Shorts (9:16) JSON presets
├── voice/                                     # Offline Windows SAPI WAV TTS, personal voice uploads, pronunciation & SRT captions
├── media/                                     # Asset rights/licensing registry, 1280x720 Pillow thumbnails & archival cloud sync
├── editor/                                    # Two-stage FFmpeg 16:9 & 9:16 renderer, job cancellation & full-frame decode QA
├── shorts/                                    # Hook candidate scorer, 9:16 vertical reframing (`blur_pad`/`center`/`top_focus`) & SRT
├── publishing/                                # SEO metadata validator, release manifest packager & mandatory PublishApprovalGate
├── analytics/                                 # Channel performance snapshots, Shorts vs Long-Form comparison & topic leaderboard
├── tests/                                     # 61-test pytest verification suite (synthetic media, zero private data)
└── docs/                                      # Complete architecture, API, DB, pipeline, backtest, security & test documentation
```

---

## 3. Private Data Layout (`D:\ai-video-studio-data`, Outside Git)

```text
D:\ai-video-studio-data\
├── config/              # Optional user-supplied OAuth client secret (youtube_client_secret.json, never in Git)
├── media-sources/       # Uploaded reference clips, licensed B-roll, generated background plates
├── recordings/          # Personal creator voice recordings (private; cloud upload blocked by default)
├── renders/             # Generated 16:9 MP4s, 9:16 Shorts, SAPI WAV narration, SRT captions, 1280x720 PNG thumbnails & packages
├── temp/                # Per-job scratch clips, Pillow RGBA overlays, contact sheets & rotating backend.log
├── models/              # Local AI caches (huggingface/, whisper/, tts/) kept off C:
└── db/                  # SQLite WAL database (ai_video_studio.db) + online backups/
```

---

## 4. End-to-End 16-Stage Production Pipeline

```mermaid
flowchart LR
    S1["1. Research"] --> S2["2. Niche Selection"]
    S2 --> S3["3. Topic Selection"]
    S3 --> S4["4. Script Generation"]
    S4 --> S5["5. Fact Checking"]
    S5 --> S6["6. Storyboard"]
    S6 --> S7["7. Asset Selection"]
    S7 --> S8["8. Narration"]
    S8 --> S9["9. Timeline Editing"]
    S9 --> S10["10. FFmpeg Rendering"]
    S10 --> S11["11. Decode & Sync QA"]
    S11 --> S12["12. Shorts Generation"]
    S12 --> S13["13. Thumbnail"]
    S13 --> S14["14. SEO Metadata"]
    S14 --> S15["15. Human Approval"]
    S15 --> S16["16. Publishing Package"]
```

Every stage persists structured records in SQLite (`projects.workflow_stage` plus dedicated stage tables) so work resumes cleanly across restarts.

---

## 5. Core Subsystem Architecture

- **Database Layer ([database/models.py](file:///D:/ai-video-studio/database/models.py), [database/session.py](file:///D:/ai-video-studio/database/session.py)):** 23 SQLAlchemy 2.x tables running on SQLite with `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, `PRAGMA foreign_keys=ON`, idempotent `_ADDITIVE_MIGRATIONS`, and `sqlite3.Connection.backup()` online snapshots.
- **Anti-Leakage Historical Backtesting ([intelligence/backtesting.py](file:///D:/ai-video-studio/intelligence/backtesting.py)):** Enforces `outcome_timestamp > prediction_timestamp`, strips future outcome columns via `PointInTimeFeatureRow`, computes channel median priors strictly from historical videos whose `outcome_timestamp <= fold_pred_start`, and benchmarks `opportunity_radar` against `random_baseline` and `simple_views_to_median_baseline`.
- **Two-Stage FFmpeg Renderer ([editor/renderer.py](file:///D:/ai-video-studio/editor/renderer.py)):** Renders normalized per-scene segments with Pillow RGBA lower-thirds/captions (`h264_qsv` hardware acceleration when available, automatic `libx264` fallback), concatenates scenes, mixes WAV narration + optional ducked background music, runs post-render `ffprobe` + full-frame `ffmpeg -v error -i out.mp4 -f null -` decode + A/V duration delta verification, supports live subprocess cancellation, and cleans temporary scratch files.
- **13-Role Resource-Aware Orchestrator ([intelligence/orchestrator.py](file:///D:/ai-video-studio/intelligence/orchestrator.py), [intelligence/budget.py](file:///D:/ai-video-studio/intelligence/budget.py)):** Routes 9 deterministic/local roles at `0` monthly units and guards 4 generative roles behind SHA-256 request caching and a configurable 200-unit monthly budget (`80%` warning, `100%` hard-stop).
