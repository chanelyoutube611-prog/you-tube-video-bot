# FastAPI REST API Reference

Base URL: `http://127.0.0.1:8000`  
Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`

---

## 1. System, Overview & Media Streaming
- `GET /api/health` — Live service health, runtime versions, governance flags, and DB counters.
- `GET /api/overview` — Real SQLite telemetry across all 16 studio workspaces, budget, analytics, and export presets.
- `GET /api/doctor` — Unified Environment Doctor (`ffmpeg` filters, `h264_qsv` probing, CPU/RAM/disk headroom, skill status).
- `GET /api/skill/status` — `video-reference-analyzer` 6-file workspace manifest verification.
- `GET /api/media/stream?path=<abs_path_in_data_root>` — Safe media streamer for `<video>`, `<audio>`, and `<img>` previews (rejects any path outside `DATA_ROOT` with `HTTP 400`).
- `GET /api/system/backups`, `POST /api/system/backups/create`, `POST /api/system/backups/restore` — Online WAL-safe SQLite backups with `PRAGMA integrity_check`.

## 2. Projects & Resumable Jobs
- `GET /api/projects`, `POST /api/projects`, `PATCH /api/projects/{project_id}` — Manage projects and advance across the 16 workflow stages.
- `GET /api/jobs`, `POST /api/jobs`, `PATCH /api/jobs/{job_id}` — Manage resumable jobs and checkpoints.
- `POST /api/jobs/{job_id}/cancel` — Terminate active tracked FFmpeg subprocesses and mark job `cancelled`.

## 3. Opportunity Radar & Historical Backtesting
- `GET /api/niches`, `POST /api/niches/evaluate` — 9-factor Opportunity Radar scoring with SHA-1 fingerprint upsert.
- `GET /api/topics`, `POST /api/topics` — Create and list video topic candidates.
- `GET /api/backtests/datasets`, `POST /api/backtests/datasets/synthetic`, `POST /api/backtests/datasets/import` — Generate labelled synthetic datasets or import validated CSV/JSON historical snapshots.
- `GET /api/backtests/runs`, `POST /api/backtests/run` — Execute anti-leakage `walk_forward` or `time_split` evaluations against Random and Simple Views/Median baselines.

## 4. Research, Provenance, Scripts & Reference Analysis
- `GET /api/provenance/sources`, `POST /api/provenance/sources` — Record research sources, credibility scores, and citation keys.
- `GET /api/provenance/claims`, `POST /api/provenance/claims` — Record factual claims (enforces verified source links on `supported` claims).
- `GET /api/scripts`, `POST /api/scripts/generate`, `PATCH /api/scripts/{script_id}` — Generate, edit, and score original long-form and Shorts scripts.
- `POST /api/reference/inspect` — Assess platform URL access boundaries without bypassing platform controls.
- `POST /api/references/upload`, `POST /api/references/analyze-local`, `GET /api/references` — Upload local video and run `PySceneDetect` + Pillow contact sheet + pacing recipe + blueprint pipeline (cached by SHA-256).
- `POST /api/reference/validate-edit-plan` — Validate JSON Edit Plans against `edit-plan.schema.json` and asset rights clearance.

## 5. Assets, Narration, Timelines, Shorts & Thumbnails
- `GET /api/assets`, `POST /api/assets/register`, `POST /api/assets/upload`, `POST /api/assets/generate-procedural` — Rights-verified Asset Library.
- `GET /api/narration/voices`, `GET/POST /api/narration/pronunciations`, `GET /api/narration/tracks`, `POST /api/narration/synthesize`, `POST /api/narration/upload` — Offline Windows SAPI TTS, personal recording import, and pronunciation lexicon.
- `GET /api/timelines`, `POST /api/timelines`, `POST /api/timelines/{timeline_id}/render` — 16:9 & 9:16 FFmpeg timeline rendering + full-decode & A/V sync QA.
- `GET /api/shorts`, `POST /api/shorts/detect`, `POST /api/shorts/render` — Candidate Short detection, hook scoring, and 9:16 reframed export.
- `GET /api/thumbnails`, `POST /api/thumbnails/render` — Original 1280×720 PNG thumbnail generation.

## 6. Publishing, Analytics, 13 Agents & Resource Control
- `GET /api/publishing/oauth-status`, `GET/POST /api/publishing/packages` — Prepare release packages and check OAuth readiness.
- `POST /api/publishing/packages/{package_id}/approve` — Record explicit human publish sign-off.
- `POST /api/publishing/packages/{package_id}/dispatch` — Enforces `PublishApprovalGate` (`HTTP 403` if unapproved; never auto-publishes).
- `GET/POST /api/analytics/snapshots`, `GET /api/analytics/summary` — Recorded channel stats, Long-Form vs Shorts comparison, and topic leaderboard.
- `GET /api/agents/roles`, `GET /api/agents/runs`, `POST /api/agents/execute` — 13 logical specialist agent roles with SHA-256 dedup caching and budget checks.
- `GET /api/resources/status`, `PATCH /api/resources/budget`, `POST /api/resources/colab-bundle` — Google AI Pro resource monitor, 200-unit monthly budget, and optional Colab notebook export.
- `GET /api/cloud/status`, `GET /api/cloud/sync`, `POST /api/cloud/sync/queue`, `POST /api/cloud/sync/run`, `POST /api/cloud/restore/{sync_id}` — User-approved archival sync and verified restore.
