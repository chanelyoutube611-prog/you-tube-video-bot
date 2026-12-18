# Security Policy & Audit Controls

AI Video Studio is a local-first desktop/web studio whose repository (`https://github.com/chanelyoutube611-prog/you-tube-video-bot.git`) is public. Protecting creator credentials, private voice recordings, and local system integrity is mandatory.

---

## 1. Security Controls Implemented

| Domain | Implemented Control | Module / Enforcement |
| :--- | :--- | :--- |
| **OAuth 2.0 & Token Storage** | RFC 7636 PKCE (`S256` challenge) + cryptographic CSRF `state` validation; client secrets and tokens live exclusively in `<DATA_ROOT>\config\` outside Git with Windows `icacls` current-user-only NTFS ACLs (`0o600`). | [`config/oauth.py`](config/oauth.py) |
| **Path Traversal Prevention** | Every file-streaming (`/api/media/stream`), backup/restore, Whisper transcription, and cloud-sync endpoint resolves paths with `Path.resolve().relative_to(data_root.resolve())` and rejects escapes with `HTTP 400`/`403`. | [`backend/main.py`](backend/main.py) |
| **Command Injection & Subprocesses** | All `ffmpeg`, `ffprobe`, `icacls`, and PowerShell SAPI invocations execute with argument arrays (`shell=False`). Offline Windows SAPI TTS reads text from UTF-8 files and reads voice names from child environment variable `AVS_TTS_VOICE`. | [`editor/renderer.py`](editor/renderer.py), [`voice/narration.py`](voice/narration.py), [`config/oauth.py`](config/oauth.py) |
| **Upload & Filename Validation** | Uploaded media, voice recordings, and transferred presets sanitize filenames (`[A-Za-z0-9._-]`), enforce size caps, validate JSON schemas, and never execute uploaded content. | [`backend/main.py`](backend/main.py), [`video-reference-analyzer/src/video_reference_analyzer/transfer.py`](video-reference-analyzer/src/video_reference_analyzer/transfer.py) |
| **Prompt Import Sanitization** | Prompt Studio JSON imports enforce schema checks, template count/length caps, binary control-character rejection, secret-pattern rejection (`AIza...`, `ghp_...`), and prompt-injection guardrail scanning. | [`prompts/engine.py`](prompts/engine.py) |
| **Private Recording Cloud Guard** | Personal recordings (`recordings/`) and raw source footage (`media-sources/`) are hard-blocked from archival sync unless `allow_private_recording_upload=True` **and** `user_approved=True` per file. | [`media/cloud_sync.py`](media/cloud_sync.py) |
| **Database & Backup Integrity** | SQLite runs locally with `WAL` journaling and `PRAGMA foreign_keys=ON`. Online backups use `sqlite3.Connection.backup()`, record SHA-256 manifests, and verify `PRAGMA integrity_check == 'ok'` before restore. | [`database/session.py`](database/session.py), [`database/backup.py`](database/backup.py), [`scripts/backup.ps1`](scripts/backup.ps1), [`scripts/restore.ps1`](scripts/restore.ps1) |
| **Safe Logging & Zero PII** | Health/OAuth endpoints expose boolean readiness flags only—never secret values. Automated test `test_no_personal_windows_username_in_docs` scans tracked docs to prevent Windows username leaks. | [`config/settings.py`](config/settings.py), [`tests/test_milestone1_and_resources.py`](tests/test_milestone1_and_resources.py) |
| **Mandatory Human Publish Gate** | `ALLOW_AUTO_PUBLISH` is locked to `False` by Pydantic validator and `PublishApprovalGate`. Unapproved publish dispatch or upload preparation returns `HTTP 403`. | [`config/settings.py`](config/settings.py), [`publishing/gate.py`](publishing/gate.py), [`publishing/youtube_api.py`](publishing/youtube_api.py) |

---

## 2. Reporting a Security Issue

- Do **not** attach real OAuth tokens, `.env` files, or private recordings to GitHub issues.
- Report suspected vulnerabilities via a GitHub Security Advisory on the repository with minimal synthetic reproduction steps.
