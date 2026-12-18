# Installation & Local Development Guide

## 1. Prerequisites (Windows 10/11 x64)

All required tools are free and open-source:

```powershell
winget install --id Git.Git --exact --silent
winget install --id Python.Python.3.12 --exact --silent
winget install --id OpenJS.NodeJS.LTS --exact --silent
winget install --id Gyan.FFmpeg --exact --silent
```

Restart your terminal after installation so updated `PATH` entries load.

---

## 2. Clone Repository & Prepare Private Storage

```powershell
git clone https://github.com/chanelyoutube611-prog/you-tube-video-bot.git D:\ai-video-studio
cd D:\ai-video-studio
```

Create private unversioned storage directories on `D:\` (the backend also creates them automatically on startup):

```powershell
foreach ($d in @("media-sources","recordings","renders","temp","models\huggingface","models\whisper","models\tts","db")) {
    New-Item -ItemType Directory -Force -Path "D:\ai-video-studio-data\$d" | Out-Null
}
```

Optionally copy `.env.example` to `.env` if you need local overrides (`.env` is gitignored):

```powershell
Copy-Item .env.example .env
```

---

## 3. Install Backend Python Virtual Environment

```powershell
cd D:\ai-video-studio
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

### Optional: Local CPU TTS (`piper-tts`)

When you are ready to enable local CPU ONNX text-to-speech:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[voice]"
```

---

## 4. Install Frontend Dependencies

If PowerShell's default ExecutionPolicy blocks `npm.ps1`, invoke `npm.cmd` directly (no Windows security setting change required):

```powershell
cd D:\ai-video-studio\frontend
npm.cmd install
npm.cmd run build
```

---

## 5. Install the `video-reference-analyzer` Antigravity Skill

The workspace already includes `.agents/skills/video-reference-analyzer/`. To also make it available globally across all Antigravity conversations on Windows:

```powershell
$dest = Join-Path $env:USERPROFILE ".gemini\config\skills\video-reference-analyzer"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item "D:\ai-video-studio\.agents\skills\video-reference-analyzer\*" $dest -Recurse -Force
```

Start a new Antigravity conversation (or reload Antigravity) to verify recognition via `/video-reference-analyzer`.

---

## 6. Running the Application Locally

**Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`):**
```powershell
cd D:\ai-video-studio
.\.venv\Scripts\uvicorn.exe backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — React + Vite Frontend (`http://127.0.0.1:5173`):**
```powershell
cd D:\ai-video-studio\frontend
npm.cmd run dev
```

---

## 7. Running Automated Tests

```powershell
cd D:\ai-video-studio
.\.venv\Scripts\pytest.exe
```

Frontend typecheck & production build:

```powershell
cd D:\ai-video-studio\frontend
npm.cmd run typecheck
npm.cmd run build
```
