# Pre-Installation Audit Report — AI Video Studio

**Audit Date:** 2026-12-18  
**Target Machine:** HP EliteBook 840 G8 Notebook PC  
**Project:** AI Video Studio (Independent standalone project — zero connection to unrelated projects)

---

## 1. Detected Hardware & Drive Health

| Component | Detected Specification |
| :--- | :--- |
| **Manufacturer / Model** | HP EliteBook 840 G8 Notebook PC |
| **OS** | Microsoft Windows 10 Pro, Version `22H2` (Build `19045.6466`), 64-bit |
| **CPU** | 11th Gen Intel Core i7-1185G7 @ 3.00 GHz (4 physical cores / 8 logical threads) |
| **RAM** | 15.73 GB total (6.33–7.79 GB free at audit time) |
| **GPU** | Intel Iris Xe Graphics (integrated, Driver `32.0.101.7085`, Status `OK`) |
| **NVIDIA / CUDA** | None (`nvidia-smi` not present) |
| **Physical Storage** | `SK hynix BC501 HFM512GDJTNG-8310A` 476.9 GB NVMe SSD (`HealthStatus: Healthy`, `OperationalStatus: OK`) |
| **Drive `C:\`** | NTFS `Healthy` — 55.99 GB free / 176.33 GB total (31.8% free) |
| **Drive `D:\`** | NTFS `Healthy` — 146.37 GB free / 150.00 GB total (97.6% free) |
| **Drive `E:\`** | NTFS `Healthy` — 145.64 GB free / 150.00 GB total (97.1% free) |

### Windows 11 Upgrade Readiness
- **CPU:** Supported (11th Gen Intel Core i7-1185G7 is on Microsoft's Windows 11 supported processor list).
- **RAM:** Supported (16 GB >= 4 GB minimum).
- **Storage:** Supported (512 GB NVMe >= 64 GB minimum).
- **TPM 2.0 / UEFI Secure Boot:** Direct non-elevated WMI/UEFI queries require Administrator privileges on this account (`Unable to query` without elevation). HP EliteBook 840 G8 hardware ships with UEFI + TPM 2.0; confirm BIOS toggles via `tpm.msc` / PC Health Check if upgrading later.

---

## 2. Pre-Installation Software State

| Tool | Pre-Audit Status | Notes |
| :--- | :--- | :--- |
| **Google Antigravity** | Installed (`2.41.3`) | Active interactive session via Google AI Pro; `%USERPROFILE%\.gemini\config\skills` did not exist yet |
| **GitHub Desktop** | Installed (`4.0.1`) | Bundled Git 2.56.1 inside AppData; no standalone `git` on `PATH` |
| **winget** | Installed (`v1.30.320`) | Ready for clean open-source package installation |
| **PowerShell** | Installed (`5.1.19041.6456`) | ExecutionPolicy `Undefined` (use `npm.cmd` / direct `.venv\Scripts\python.exe` without lowering OS security policies) |
| **Git (CLI)** | Not installed | Added in Phase C |
| **Python / pip** | Not installed | `WindowsApps\python.exe` was a 0-byte Store alias (exit `9009`) |
| **Node.js / npm** | Not installed | Added in Phase C |
| **FFmpeg / ffprobe** | Not installed | Added in Phase C |
| **SQLite CLI** | Not installed | Python built-in `sqlite3` + SQLAlchemy 2.x used instead |
| **CUDA / Docker / MSVC** | Not installed | Not required (all selected wheels are prebuilt `win_amd64` / pure Python) |

---

## 3. Project Resources & GitHub Repository Inspection

| Resource | Status | Location / Findings |
| :--- | :--- | :--- |
| **GitHub Remote** | Accessible & Empty | `https://github.com/chanelyoutube611-prog/you-tube-video-bot.git`, visibility **Public**, default branch `main`, 0 commits, 0 KB |
| **Git Identity** | Pre-configured | `user.name` and `user.email` already present in global Git config (no secret tokens exposed) |
| **GitHub Desktop Clone** | Existing (Empty) | `C:\Users\Sadman Isalm\Documents\GitHub\you-tube-video-bot` — left untouched per governance |
| **Target Clone Path** | Available | `D:\ai-video-studio` did not exist |
| **Private Data Path** | Available | `D:\ai-video-studio-data` did not exist |
| **Skill ZIP** | Found & Validated | `C:\Users\Sadman Isalm\Downloads\video-reference-analyzer-antigravity-skill.zip` (11,794 bytes, SHA-256 verified, 6 valid files) |
| **Previous Reports & Presets** | **Missing** | `video_reference_analysis_kgycqNmuw30.md`, `video_reference_analysis_w2prXlnrCA8.md`, `hybrid-editing-recipe.json`, `long-form-preset.json`, `shorts-preset.json`, `editing-style-guide.md` not present on this laptop; must be transferred from original laptop |
| **AI Model Caches** | None on `C:` | All future caches redirected to `D:\ai-video-studio-data\models\` |

---

## 4. Compatibility Testing Results (Phase B)

Before installing, every system package (`winget show`) and Python package (PyPI JSON wheel & `requires_dist` inspection for Python 3.12 `win_amd64`) was validated:

| Dependency | Proposed Version | Wheel / Compiler | Internet | Cost | Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Git for Windows | `2.56.1.2` | Official x64 installer | Download only | €0 (GPL-2.0) | Clean Windows 10 x64 install |
| Python 3.12 | `3.12.10` | Official x64 installer | Download only | €0 (PSF-2.0) | Best prebuilt wheel support for AI/video packages |
| Node.js LTS | `26.15.1` | Official x64 MSI | Download only | €0 (MIT) | Compatible with Windows 10 22H2 + Vite 6 + React 19 |
| FFmpeg (`Gyan.FFmpeg`) | `9.1` | Official portable build | Download only | €0 (GPL-3.0) | Includes `ffmpeg`, `ffprobe`, `ffplay`; supports Intel QSV & CPU `libx264` |
| `fastapi` / `uvicorn` | `0.168.3` / `0.58.0` | Prebuilt wheels, no compiler | PyPI only | €0 (MIT/BSD) | Python `>=3.11` |
| `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.4` | Prebuilt wheels, no compiler | PyPI only | €0 (MIT) | Typed config & API validation |
| `sqlalchemy` | `2.1.10` | `cp312-win_amd64` wheel | PyPI only | €0 (MIT) | Lightweight SQLite ORM (WAL + FK) |
| `pillow` | `11.3.0` (`<12.0`) | `cp312-win_amd64` wheel | PyPI only | €0 (MIT-CMU) | **Correction applied:** MoviePy `2.2.1` requires `pillow<12.0,>=9.2.0`; constrained in `pyproject.toml` to prevent conflict with Pillow 13 |
| `scenedetect` + `opencv-python` | `0.7.4` + `5.1.0.95` | Prebuilt `win_amd64` wheel | PyPI only | €0 (BSD/Apache-2.0) | **Correction applied:** `scenedetect` depends directly on `opencv-python`; omitted `opencv-python-headless` to prevent `cv2` namespace conflict |
| `moviepy` | `2.2.1` | Pure Python wheel | PyPI only | €0 (MIT) | MoviePy 2.x API (`from moviepy import ...`) |
| `faster-whisper` (+ `ctranslate2`, `av`, `onnxruntime`) | `1.2.1` | Prebuilt `cp312-win_amd64` wheels | Model download on first use | €0 (MIT) | Runs on CPU `int8` without CUDA; cache routed to `D:\ai-video-studio-data\models\` |
| `piper-tts` *(optional)* | `1.9.2` | Prebuilt `cp39-abi3-win_amd64` wheel | Voice model download on use | €0 (MIT) | Kept optional (`[project.optional-dependencies] voice`) per Phase B rules |

---

## 5. Disk-Space Budget, Security Concerns & Limitations

- **Disk Estimate:** ~0.75 GB on `C:\` (system runtimes; 55.99 GB available) and ~1.0 GB on `D:\` for baseline `.venv` + `node_modules` (146.37 GB available for media, renders, and local model caches).
- **Public Repository Security Risk:** `chanelyoutube611-prog/you-tube-video-bot` is **Public**. Strict `.gitignore` protection and storing all private data outside Git in `D:\ai-video-studio-data\` are mandatory.
- **No NVIDIA CUDA GPU:** Local transcription (`faster-whisper`) runs on Intel i7-1185G7 CPU (`int8`), and heavy CUDA-only generative video/TTS models are unsuitable for this laptop.
- **Gemini API Quota Limitation:** Google AI Pro covers interactive Antigravity usage, **not** unlimited standalone Gemini Developer API calls. No API key or cloud billing is configured.
