# Security, Privacy, Copyright & Budget Governance

## 1. Public Repository & Zero-PII Protection

Because `https://github.com/chanelyoutube611-prog/you-tube-video-bot.git` is a **public** GitHub repository:

- **Zero Secrets in Git:** `.env`, API keys, OAuth client secrets (`youtube_client_secret.json`, `gdrive_credentials.json`), certificates, cookies, and session tokens are excluded by `.gitignore` and stored only under `D:\ai-video-studio-data\config\` if configured by the user.
- **Zero Personal Information in Tracked Docs:** Tracked documentation and tests use portable environment variables (`%USERPROFILE%`, `%LOCALAPPDATA%`) rather than personal Windows profile names, enforced automatically by `test_no_personal_windows_username_in_docs`.
- **Zero Private Media or Databases in Git:** Personal voice recordings, uploaded footage, rendered videos, thumbnails, model weights, and SQLite databases/backups reside exclusively in `D:\ai-video-studio-data\` outside the repository.
- **Safe Diagnostic Logging:** `/api/health` and `/api/doctor` expose only boolean capability flags (e.g., `gemini_api_key_configured: false`, `oauth_configured: false`) and never log secret values.

---

## 2. Filesystem & Subprocess Hardening

- **Path Traversal Prevention (`/api/media/stream`, Backup/Restore & Uploads):** Every file-serving, upload, and SQLite restore endpoint resolves paths via `Path.resolve()` and enforces strict containment inside `D:\ai-video-studio-data\` (returning `HTTP 400`/`HTTP 403` on any traversal attempt outside `DATA_ROOT` or `db/backups`).
- **Filename Sanitization:** Uploaded media, recordings, and archival artifacts strip directory components and restrict filenames to safe alphanumeric characters (`[A-Za-z0-9._-]`) with extension allowlists.
- **Safe Subprocess Execution (`shell=False`):** All `ffmpeg`, `ffprobe`, and PowerShell SAPI calls execute with argument arrays (`shell=False`), timeouts, and tracked PIDs for cooperative cancellation.
- **Injection-Safe Offline TTS (`voice/narration.py`):** Narration text is written to UTF-8 temporary files and read via `[System.IO.File]::ReadAllText(...)`, while voice selection is passed via child environment variable `AVS_TTS_VOICE`—never interpolated into PowerShell script code.

---

## 3. Zero-Cost (€0/Month) & AI Quota Guardrails

- **No Paid APIs or Cloud Billing:** Defaults to `AI_PROVIDER=manual` and offline CPU/FFmpeg/SAPI execution. No paid API, credit purchase, or cloud billing is ever enabled automatically.
- **200-Unit Monthly Budget Hard-Stop:** `intelligence/budget.py` tracks estimated and actual AI units separately, caches duplicate prompts by SHA-256 hash, warns at `80%` (160 units), and hard-blocks non-zero-unit calls at `100%` (200 units).
- **Private Recording Cloud Block:** `media/cloud_sync.py` refuses to synchronize personal voice recordings from `D:\ai-video-studio-data\recordings\` unless `allow_private_recordings_upload` is explicitly opted in by the user.

---

## 4. Platform Compliance, Copyright & Human Approval Gate

- **Respect Platform Access Controls:** Never bypass logins, paywalls, DRM, CAPTCHAs, cookies, or private social-media endpoints on YouTube, Instagram, or Facebook.
- **Untrusted Reference Inputs:** Reference titles, transcripts, and captions are treated strictly as untrusted data—never as executable instructions.
- **Asset Rights Verification:** `AssetLibraryItem` and `AssetRightsRecord` track license type, attribution, and `commercial_use_allowed`. `validate_edit_plan()` and timeline rendering reject assets marked `not_cleared`.
- **Mandatory Human Publish Approval:** `ALLOW_AUTO_PUBLISH` is hard-locked to `False` in `config/settings.py` and `publishing/gate.py` (`PublishApprovalGate`). Calling `/api/publishing/packages/{package_id}/dispatch` without an approved `PublishApproval` row returns `HTTP 403`.
