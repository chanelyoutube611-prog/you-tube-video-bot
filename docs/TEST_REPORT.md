# AI Video Studio — Verification & Test Report

## 1. Automated Test Suite Summary

All automated backend, media pipeline, database, security, historical backtesting, and frontend build/navigation suites executed on the target Windows 10 machine (`Intel Core i7-1185G7`, `16 GB RAM`, `Intel Iris Xe`).

| Suite | Exact Command | Passed | Failed | Skipped | Warnings | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Python Pytest Suite** (6 test modules) | `& "D:\ai-video-studio\.venv\Scripts\pytest.exe" -v -rs` | **67** | **0** | **0** | **0** | **PASS** |
| **Ruff Correctness & Security Lint** | `& "D:\ai-video-studio\.venv\Scripts\ruff.exe" check .` | **0 errors** | **0** | **0** | **0** | **PASS** |
| **Frontend TypeScript Check** | `& npm.cmd run typecheck` (`tsc --noEmit`) | **PASS** | **0** | **0** | **0** | **PASS** |
| **Frontend Navigation & Workflow Tests** | `& npm.cmd test` (`node --test tests/navigation.test.mjs`) | **2** | **0** | **0** | **0** | **PASS** |
| **Frontend Production Bundle Build** | `& npm.cmd run build` (`tsc -b && vite build`) | **36 modules** | **0** | **0** | **0** | **PASS** |
| **Windows PowerShell Lifecycle Suite** | `install.ps1`, `doctor.ps1`, `backup.ps1`, `restore.ps1`, `update.ps1` (`-Rollback`), `uninstall.ps1` | **16/16 Doctor + Rollback** | **0** | **0** | **0** | **PASS** |
| **SQLite WAL & Integrity Audit** | `PRAGMA journal_mode; PRAGMA foreign_keys; PRAGMA integrity_check; PRAGMA foreign_key_check;` | **29 tables** (`wal`, `fk=1`, `ok`, `0` violations) | **0** | **0** | **0** | **PASS** |

### Pytest Module Breakdown (67 Parameterized & Integration Tests)
- `tests/test_environment_and_skill.py` (**40 passed**): 20 core package & module imports, workspace `video-reference-analyzer` manifest integrity, global vs. workspace SHA-256 parity (6/6 files), and 18 `.gitignore` secret/media/DB exclusion checks.
- `tests/test_backend_and_database.py` (**9 passed**): FastAPI health & governance flags, WAL mode, project & resumable job CRUD, 5 platform/local-path reference boundary checks, JSON EDL schema & asset-rights validation, and mandatory human publish approval gate.
- `tests/test_milestone1_and_resources.py` (**7 passed**): Environment Doctor endpoint, 9-factor Opportunity Radar SQLite persistence, local `PySceneDetect` + Pillow contact-sheet + SHA-256 cache pipeline, provenance & Fact Checker agent, 200-unit monthly budget warning (80%) & hard-stop (100%) + deduplication cache, private-recording cloud sync guard + verified restore, and zero-PII personal Windows username scan across all tracked docs.
- `tests/test_full_production_and_backtest.py` (**4 passed**): Full 15-step end-to-end video production & approval pipeline (`16:9` MP4 + `ffprobe` + full-frame decode + `9:16` Short + `1280x720` thumbnail + `.srt` + `/api/media/stream` traversal block + `PublishApprovalGate` `403`→`200`), anti-leakage `walk_forward` & `time_split` historical backtesting against baselines, all 13 logical specialist agent executions, and job cancellation + online SQLite backup/restore + YouTube analytics + Colab `.ipynb` bundle export.
- `tests/test_media_pipeline.py` (**1 passed**): Synthetic FFmpeg video generation, `ffprobe` stream inspection, and frame extraction.
- `tests/test_v11_prompt_studio_integrations_and_installer.py` (**6 passed**): Prompt Studio 21-category library, variables, versioning/restore, rubric evaluation, A/B compare, 10-stage human-approved chains, 5 model exports, Agent Instruction Generator & injection-safe JSON import/export; OAuth 2.0 PKCE + token refresh + Google Drive v3 resumable HTTP 308 chunked upload/conflict/restore; YouTube Data API v3 + Analytics v2 sync + real two-horizon historical backtest import + human upload-prep gate; Whisper CPU `int8` resumable `Range` download/cancel & subtitle timestamp validator + Colab return import + 6-file PII-sanitizing transfer importer; additive SQLite migration preservation + PowerShell `install.ps1`, `doctor.ps1`, `backup.ps1`, `restore.ps1`, `update.ps1` (`-Rollback`), and `uninstall.ps1` data-preservation tests; plus `Settings` Windows `PATH` deduplication and `DATA_ROOT` re-anchoring.

---

## 2. Investigation & Resolution of Previous Smoke-Test Exit Code 1

Before recording persistent render verification, the earlier smoke-test failure (`exit code 1`) was diagnosed and traced to three concrete root causes, all permanently resolved:

1. **PowerShell `-c "..."` quoting collision:** Multiline Python one-liners passed via `python.exe -c "..."` broke on nested braces/quotes in Windows PowerShell 5.1. *Resolution:* Pipe verification scripts cleanly via `@' ... '@ | & python.exe -`.
2. **Windows SAPI empty voice string (`$null.Trim()`) + unrefreshed IDE `PATH` for WinGet `ffmpeg`:** When `voice_name=""`, reading a 0-byte temp file in PowerShell produced `$null`, causing `$null.Trim()` to throw and fall back to `ffmpeg`, which raised `FileNotFoundError [WinError 2]` in processes started before WinGet updated Registry `PATH`. *Resolution:* Bound `AVS_TTS_VOICE` safely via child environment variable (`([string]$env:AVS_TTS_VOICE).Trim()`) in `voice/narration.py` so `windows_sapi` succeeds natively, and added automatic Windows Registry (`Machine` + `User`) `Path` hydration in `Settings.ensure_storage_dirs()` (`config/settings.py`) so `ffmpeg` and `ffprobe` always resolve without requiring an IDE reboot.
3. **Windows `WinError 32` file handle lock on `backend.log` during temp directory teardown:** Rotating file handlers remained open after `TestClient` exit. *Resolution:* Added `close_logging_handlers()` in `backend/logging_config.py` invoked automatically in FastAPI's `lifespan` shutdown hook (`backend/main.py`).

---

## 3. Real Video-Production Verification Results

Executed against persistent synthetic assets on `D:\ai-video-studio-data\renders\verification_suite\` (no private recordings used):

| Artifact | Output Path | Size (Bytes) | Verified Metadata & QA Results |
| :--- | :--- | :---: | :--- |
| **Offline Narration WAV** | `D:\ai-video-studio-data\renders\verification_suite\verification_narration.wav` | `384,470` | Engine: `windows_sapi`, duration: `8.717s`, phonetic dictionary applied |
| **720p 16:9 Long-Form Video** | `D:\ai-video-studio-data\renders\verification_suite\verification_720p_16x9.mp4` | `183,058` | `1280x720` (`16:9`), `h264` + `aac`, `has_audio=True`, `video_duration=7.0s`, `audio_duration=7.0s`, `av_sync_delta_s=0.0s`, `full_decode_exit_code=0`, `full_decode_ok=True` |
| **Long-Form Subtitles** | `D:\ai-video-studio-data\renders\verification_suite\verification_720p_16x9.srt` | `173` | Non-empty UTF-8 `.srt` timecoded captions verified |
| **720×1280 9:16 Vertical Short** | `D:\ai-video-studio-data\renders\verification_suite\verification_short_720x1280.mp4` | `149,177` | `720x1280` (`9:16`), `blur_pad` reframe, `h264` + `aac`, `has_audio=True`, `video_duration=5.0s`, `audio_duration=5.0s`, `av_sync_delta_s=0.0s`, `full_decode_exit_code=0`, `full_decode_ok=True`, `.srt` present |
| **1280×720 Thumbnail PNG** | `D:\ai-video-studio-data\renders\verification_suite\verification_thumbnail_1280x720.png` | `31,148` | Verified Pillow image dimensions `1280x720`, mode `RGB`, template `high_contrast_split` |
| **v1.1 720p 16:9 Long-Form Video** | `D:\ai-video-studio-data\renders\v1_1_verification\v11_long_form_1280x720.mp4` | `202,675` | `1280x720` (`16:9`), `has_audio=True`, `duration=8.0s`, `decode_ok=True` |
| **v1.1 720×1280 9:16 Vertical Short** | `D:\ai-video-studio-data\renders\v1_1_verification\v11_short_720x1280.mp4` | `153,182` | `720x1280` (`9:16`), `blur_pad`, `has_audio=True`, `duration=5.5s`, `decode_ok=True` |
| **v1.1 Subtitles (.srt / .vtt)** | `D:\ai-video-studio-data\renders\subtitles\v11_long_form_1280x720_1797568910.srt` | — | `.srt` + `.vtt` generated, `timestamps_valid=True` |
| **v1.1 1280×720 Thumbnail PNG** | `D:\ai-video-studio-data\renders\v1_1_verification\v11_thumbnail_1280x720.png` | `38,217` | Verified Pillow image dimensions `1280x720`, `high_contrast_split` |

---

## 4. Historical Backtesting Verification Results

Executed via `intelligence/backtesting.py` on the clearly labelled synthetic benchmark (`seed=42`, `N=120` snapshots across 4 niches, `reproducible_across_runs=True`, `leakage_checks_passed=True`, `chronological_folds_strictly_ordered=True`):

- **Walk-Forward (4 chronological folds, `N=96` evaluated predictions, 6 true `>=2.5x` outliers, Score Stability `91.34/100`):**
  - `random_baseline`: `Precision@5 = 0.0%`, `Recall@5 = 0.0%`, `NDCG@5 = 0.0000`, `Spearman = 0.0330`, `Outlier Acc = 54.17%`, `FPR = 46.67%`
  - `simple_views_to_median_baseline`: `Precision@5 = 0.0%`, `Recall@5 = 0.0%`, `NDCG@5 = 0.0000`, `Spearman = 0.5219`, `Outlier Acc = 93.75%`, `FPR = 0.0%`
  - `opportunity_radar`: `Precision@5 = 20.0%` (`Precision@3 = 33.33%`), `Recall@5 = 16.67%`, `NDCG@5 = 0.2139`, `Spearman = 0.7434`, `Outlier Acc = 93.75%`, `FPR = 0.0%`
- **Chronological Time-Split (60% historical prior / 40% holdout test, `N=48`, 2 true `>=2.5x` outliers):**
  - `random_baseline`: `Precision@5 = 0.0%`, `Spearman = -0.0938`, `Outlier Acc = 50.0%`, `FPR = 50.0%`
  - `simple_views_to_median_baseline`: `Precision@5 = 0.0%`, `Spearman = 0.3244`, `Outlier Acc = 95.83%`, `FPR = 0.0%`
  - `opportunity_radar`: `Precision@5 = 20.0%`, `Recall@5 = 50.0%`, `NDCG@5 = 0.3066`, `Spearman = 0.8430`, `Outlier Acc = 95.83%`, `FPR = 0.0%`

Full methodology and real-vs-synthetic disclaimers are recorded in [docs/OPPORTUNITY_RADAR_BACKTEST_REPORT.md](OPPORTUNITY_RADAR_BACKTEST_REPORT.md).

---

## 5. Live 16-Route Browser & Resource Monitor Verification

Verified live in Chromium against `http://127.0.0.1:5173` connected to FastAPI on `http://127.0.0.1:8000`:

- **Top Status Bar:** Confirmed `API Online`, `€0 Extra Spend`, `Human Gate`, and `Refresh Data` (`GET /api/health` → `200 OK`).
- **All 16 Navigation Pages Rendered Cleanly:** Zero blank views, zero console errors, and zero `4xx`/`5xx` HTTP errors across `Overview`, `Opportunity Radar`, `Historical Backtesting`, `Research Workspace`, `Script Studio`, `Video Reference Analyzer`, `Asset Library`, `AI Narration Studio` (live Windows voices `Hazel`, `David`, `Zira`), `Video Production Studio`, `Shorts Factory`, `Thumbnail Studio`, `Publishing Center`, `YouTube Analytics`, `AI Agents Control Center`, `Resource & Usage Monitor`, and `System Health & Settings`.
- **Live Agent & Resource Round-Trips:** Executed `Orchestrator Agent` (`POST /api/agents/execute` → `201`, `completed`, `0` units consumed, audit history updated); verified `200`-unit monthly budget gauge (`80%` warning, `100%` hard-stop), verified-vs-reported Google AI Pro entitlements, `Disabled (Local D: Only)` default cloud sync safety, and all **8 `PASS`** checks in Environment Doctor (`Python 3.12.10`, `FFmpeg 9.1`, `FFprobe`, production filters, `h264_qsv`, `6/6` skill files, `145.68 GB` free on `D:`, and `ALLOW_AUTO_PUBLISH=false`).
