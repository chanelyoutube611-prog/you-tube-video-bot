# AGENTS.md — Universal AI Agent Installation & Engineering Guide

Welcome, coding agent (**Google Antigravity**, **Claude Code**, **OpenAI Codex**, **Cursor**, or **Gemini CLI**).

If the user asked you:
> **"Read AGENTS.md and install AI Video Studio on this device."**

follow **Section 1** step by step. Do not skip health verification and never modify unrelated directories or global Windows security policies.

---

## 1. Autonomous Installation Runbook (Windows)

1. **Inspect prerequisites (read-only check first):**
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -DryRun
   ```
2. **Run the automated installer:**
   - If `git`, `python` (`3.11`–`3.13`), `node` (LTS), and `ffmpeg` are already installed:
     ```powershell
     powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -CreateDesktopShortcut
     ```
   - If any system tool is missing and WinGet is available:
     ```powershell
     powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -AutoInstallDeps -CreateDesktopShortcut
     ```
   - To choose a custom private data drive/folder (defaults to `D:\ai-video-studio-data` when `D:\` exists, otherwise `%USERPROFILE%\ai-video-studio-data`):
     ```powershell
     powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -DataRoot "D:\ai-video-studio-data" -CreateDesktopShortcut
     ```
3. **Verify health & run automated tests:**
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\doctor.ps1
   .\.venv\Scripts\pytest.exe -q
   Set-Location .\frontend; npm.cmd test; npm.cmd run build; Set-Location ..
   ```
4. **Launch the application (two terminals or `start-studio.cmd`):**
   - Backend API (`http://127.0.0.1:8000`):
     ```powershell
     .\.venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000
     ```
   - Studio UI (`http://127.0.0.1:5173`):
     ```powershell
     Set-Location .\frontend; npm.cmd run dev
     ```

---

## 2. Maintenance, Safe Updates, Backups & Rollback

| Task | Command |
| :--- | :--- |
| **Environment Doctor** | `powershell -ExecutionPolicy Bypass -File .\scripts\doctor.ps1` |
| **Repair Installation** | `powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Repair` |
| **Online SQLite & Prompts Backup** | `powershell -ExecutionPolicy Bypass -File .\scripts\backup.ps1` |
| **Check for GitHub Updates** | `powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1 -CheckOnly` |
| **Apply Safe Fast-Forward Update** | `powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1` |
| **Roll Back Last Update** | `powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1 -Rollback` |
| **Restore Specific Backup** | `powershell -ExecutionPolicy Bypass -File .\scripts\restore.ps1 -BackupPath "<path-to-backup.db>"` |
| **Uninstall Runtime (Keep User Data)** | `powershell -ExecutionPolicy Bypass -File .\scripts\uninstall.ps1` |

---

## 3. Architecture & Workspace Skills

Discoverable project skills live in `.agents/skills/`:
- `.agents/skills/video-reference-analyzer/SKILL.md` — Timestamped video reference analysis, `PySceneDetect`, recipes & edit-plan schema validation *(keep byte-identical to global install)*.
- `.agents/skills/prompt-engineering-studio/SKILL.md` — Prompt Studio variables (`{{niche}}`, `{{target_audience}}`, `{{video_length}}`, `{{tone}}`, `{{language}}`, `{{platform}}`), 10-stage chains & multi-model exports.
- `.agents/skills/youtube-research-and-seo/SKILL.md` — 9-factor Opportunity Radar, anti-leakage chronological backtesting & provenance-backed SEO packaging.
- `.agents/skills/studio-installer-and-devops/SKILL.md` — Safe Windows lifecycle, backup, migration, and release operations.

### Module Map
- `backend/` — FastAPI REST API (`backend/main.py`, `backend/schemas.py`).
- `frontend/` — 17-page React 19 + TypeScript + Vite 6 dark cinematic interface (`frontend/src/`).
- `database/` — 29-table SQLAlchemy 2.x SQLite WAL ORM (`database/models.py`), additive migrations (`database/session.py`), and online backups (`database/backup.py`).
- `prompts/` — Prompt Studio 21-category YouTube library, live variable engine, rubric evaluator, 10-stage chains, and model exporters.
- `intelligence/` — Opportunity Radar, leakage-proof Historical Backtesting, 200-unit monthly AI budget guard, and 17 logical specialist agent roles.
- `voice/` — Zero-cost offline Windows SAPI TTS (`voice/narration.py`) and resumable CPU `int8` Whisper Model Download Manager (`voice/whisper_manager.py`).
- `editor/` & `shorts/` — Two-stage FFmpeg `16:9` & `9:16` renderer (`h264_qsv` / `libx264`), subprocess cancellation, and full-frame decode QA.
- `media/` — Rights-verified Asset Library, `1280x720` Pillow thumbnails, and `local_mirror` / OAuth `google_drive` resumable chunked sync (`media/google_drive.py`).
- `publishing/` & `analytics/` — Human-approval-gated release packager (`PublishApprovalGate`), YouTube Data API v3 / Analytics API v2 client (`publishing/youtube_api.py`), and channel metrics.

---

## 4. Non-Negotiable Governance Rules for All Agents

1. **Preserve Existing Systems:** Use additive modules and additive SQLite migrations (`_ADDITIVE_MIGRATIONS` in `database/session.py`). Never delete user tables or rebuild the framework stack.
2. **Strict Data Isolation:** Keep all media, personal voice recordings, OAuth tokens, model weights, and SQLite databases inside `DATA_ROOT` (`D:\ai-video-studio-data` by default), strictly outside Git.
3. **Zero Unapproved Cost (€0/Month Default):** Never enable cloud billing, paid APIs, or automatic credit purchases.
4. **Mandatory Human Publish Gate:** Never weaken `ALLOW_AUTO_PUBLISH=false` in `config/settings.py` or `publishing/gate.py`.
5. **Public-Repo Privacy:** Never commit secrets, OAuth JSONs, `.env`, or personal Windows profile paths (`C:\Users\<name>`); always use `%USERPROFILE%`.
6. **Windows PowerShell 5.1 Compatibility:** Invoke `npm.cmd` and `.venv\Scripts\*.exe` directly so strict Windows execution policies never block development.
