# Installing, Updating & Maintaining AI Video Studio (Windows)

AI Video Studio supports **both** one-prompt installation via AI coding agents (Antigravity, Claude Code, Codex) and straightforward manual installation for anyone who does not use AI coding tools.

---

## Option A — Install with an AI Coding Agent (1 Sentence)

Clone the repository, open it in **Google Antigravity**, **Claude Code**, or **OpenAI Codex**, and say:

> **"Read AGENTS.md and install AI Video Studio on this device."**

The agent will run preflight checks, install/verify dependencies, configure private data storage outside Git, initialize SQLite + Prompt Studio, create launch shortcuts, and run `scripts/doctor.ps1`.

---

### Option B — Standard Windows Installer (`AI-Video-Studio-Setup.exe`)
1. Download `AI-Video-Studio-Setup.exe` from GitHub Releases (or build it locally via `powershell -ExecutionPolicy Bypass -File .\scripts\build-installer.ps1`).
2. Run `AI-Video-Studio-Setup.exe`:
   - Installs application code, built `frontend/dist/`, docs, and scripts to `C:\Program Files\AI Video Studio` by default (customizable; prompts for Administrator approval when installing to `Program Files` or installing prerequisites via WinGet).
   - Stores all private data, SQLite databases, OAuth tokens, recordings, and model caches **outside** the application folder (`D:\ai-video-studio-data` or `%LOCALAPPDATA%\AI Video Studio Data`), preserving them across upgrades and uninstallations.

### Option C — Manual PowerShell Installation from Source

### 1. System Prerequisites (Windows 10 / 11 64-bit)
- **Git for Windows** (`2.40+`)
- **Python** (`3.11` or `3.12` recommended; `3.12.x` verified)
- **Node.js Active LTS** (`20+` / `22+` / `26 LTS`) with `npm`
- **FFmpeg & FFprobe** (full build with `libx264`; Intel Quick Sync `h264_qsv` automatically detected if supported)

*(Tip: If any of these are missing on Windows 10/11, adding `-AutoInstallDeps` in Step 3 installs them automatically via Microsoft `winget`.)*

### 2. Clone the Repository
Open **Windows PowerShell** and run:
```powershell
git clone https://github.com/chanelyoutube611-prog/you-tube-video-bot.git D:\ai-video-studio
Set-Location "D:\ai-video-studio"
```
*(If your PC only has a `C:` drive, clone to `%USERPROFILE%\ai-video-studio` instead—the installer automatically adapts!)*

### 3. Run the One-Command Windows Installer
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -AutoInstallDeps -CreateDesktopShortcut
```

What `install.ps1` does automatically:
1. Detects `git`, `python`, `node`, `ffmpeg`, and `ffprobe` (installing missing ones via `winget` when `-AutoInstallDeps` is passed).
2. Creates your private data folder outside Git (`D:\ai-video-studio-data` if `D:\` exists, or `%USERPROFILE%\ai-video-studio-data`, overridable via `-DataRoot "E:\studio-data"`).
3. Generates a local `.env` from `.env.example` (never overwriting an existing `.env`).
4. Creates `.venv` and installs all Python dependencies (`pip install -e ".[dev]"`).
5. Installs frontend packages (`npm.cmd install`) and builds the production bundle (`npm.cmd run build`).
6. Initializes the 29-table SQLite WAL database and seeds all 21 YouTube Prompt Studio templates + the 10-stage production chain.
7. Creates `start-studio.cmd` and an optional **AI Video Studio** shortcut on your Desktop.
8. Executes `scripts/doctor.ps1` to verify every subsystem.

### 4. Launch AI Video Studio
Double-click **AI Video Studio** on your Desktop (or run `.\start-studio.cmd`), or start the two servers manually:

**Terminal 1 (Backend API — `http://127.0.0.1:8000`):**
```powershell
Set-Location "D:\ai-video-studio"
& ".\.venv\Scripts\uvicorn.exe" backend.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 (Studio Frontend — `http://127.0.0.1:5173`):**
```powershell
Set-Location "D:\ai-video-studio\frontend"
& npm.cmd run dev
```

Open **`http://127.0.0.1:5173`** in your browser.

---

## Optional OAuth Setup (Google Drive & YouTube Data API v3)

AI Video Studio works **100% offline with zero external credentials**. If you want to connect your own Google Drive archival folder or YouTube channel statistics:

1. In Google Cloud Console, create a free **Desktop App OAuth 2.0 Client ID** (do **not** enable paid billing).
2. Save the downloaded JSON outside Git in `<DATA_ROOT>\config\`:
   - Google Drive: `D:\ai-video-studio-data\config\gdrive_client_secret.json`
   - YouTube Data/Analytics API: `D:\ai-video-studio-data\config\youtube_client_secret.json`
3. Authorize via **Prompt Studio → Tab 4 (Whisper, OAuth & Resource Transfer Hub)** or `POST /api/oauth/{service}/start`. Tokens are saved locally with user-only Windows `icacls` NTFS permissions. Automatic video publishing remains permanently disabled.

---

## Updating, Repairing, Backing Up, Rolling Back & Uninstalling

All lifecycle commands preserve your private user data in `D:\ai-video-studio-data`:

```powershell
# 1. Run full health diagnostics
powershell -ExecutionPolicy Bypass -File .\scripts\doctor.ps1

# 2. Repair broken virtual environment or dependencies
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Repair

# 3. Create an online WAL-safe SQLite + Prompt Library backup
powershell -ExecutionPolicy Bypass -File .\scripts\backup.ps1

# 4. Check GitHub for new commits without changing local files
powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1 -CheckOnly

# 5. Safely update from GitHub (auto-creates pre-update backup + runs additive DB migrations)
powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1

# 6. Roll back the last update (add -RestoreDbOnRollback to also revert SQLite snapshot)
powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1 -Rollback

# 7. Restore a specific SQLite backup file
powershell -ExecutionPolicy Bypass -File .\scripts\restore.ps1 -BackupPath "D:\ai-video-studio-data\db\backups\<backup_file>.db"

# 8. Uninstall build environments & shortcuts while keeping all user data intact
powershell -ExecutionPolicy Bypass -File .\scripts\uninstall.ps1
```
