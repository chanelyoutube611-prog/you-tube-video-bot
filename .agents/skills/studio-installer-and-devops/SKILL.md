---
name: studio-installer-and-devops
description: Install, diagnose, back up, update, roll back, and package AI Video Studio on Windows while preserving private user data in D:\ai-video-studio-data.
---

# Studio Installer, Maintenance & DevOps Skill

Use this skill when installing AI Video Studio on a new Windows machine, diagnosing environment issues, performing safe updates from GitHub, or preparing releases.

## 1. Lifecycle Scripts (`scripts/`)

Always prefer the built-in PowerShell scripts (invoked with `powershell -ExecutionPolicy Bypass -File ...` so machine execution policies are never weakened globally):

- **Install / Repair:** `.\scripts\install.ps1` (or `.\scripts\install.ps1 -Repair`)
- **Health Diagnostics:** `.\scripts\doctor.ps1`
- **Online Backup:** `.\scripts\backup.ps1`
- **Safe GitHub Update:** `.\scripts\update.ps1` (automatically creates a pre-update SQLite backup; supports `.\scripts\update.ps1 -Rollback`)
- **Verified Restore:** `.\scripts\restore.ps1 -BackupPath <path>`
- **Safe Uninstall:** `.\scripts\uninstall.ps1` (preserves `D:\ai-video-studio-data` by default)

## 2. Non-Negotiable Safety Rules

1. **Data Isolation:** Never store or stage `.env`, OAuth tokens (`youtube_token.json`, `gdrive_token.json`), SQLite databases, voice recordings, rendered videos, or Whisper weights inside the Git repository.
2. **Pre-Update Backup:** Always run an online WAL-safe SQLite backup (`sqlite3.Connection.backup()`) and record the previous Git commit SHA before pulling updates or running additive migrations.
3. **Zero PII & Secrets Before Push:** Run `pytest` (including `test_no_personal_windows_username_in_docs` and `.gitignore` tests) and `ruff check` before pushing or tagging a release.
