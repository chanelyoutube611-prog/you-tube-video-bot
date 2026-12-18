# Third-Party Open-Source Evaluation, Integration & License Compliance

**Project:** AI Video Studio (`D:\ai-video-studio`)  
**Target Hardware:** Windows 10 Pro 22H2 · Intel Core i7-1185G7 (4C/8T) · 16 GB RAM · Intel Iris Xe (no NVIDIA CUDA)  
**Budget & Legal Policy:** €0/month additional spend · Permissive open-source licenses only (MIT, BSD-3-Clause, Apache-2.0, CC0-1.0) · Zero wholesale repository copying · Mandatory human publish approval (`ALLOW_AUTO_PUBLISH=false`)

---

## 1. Evaluated Repositories & Community Alternatives

| Project | Stars / Adoption | Activity & Latest Release | License | Windows / i7-1185G7 Fit | Security & Dependency Posture | Integration Decision |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **[`Breakthrough/PySceneDetect`](https://github.com/Breakthrough/PySceneDetect)** | ~5,800+ stars · Industry-standard Python shot boundary detector | Active · `v0.7.4` · Stable releases & active issue triage | **BSD 3-Clause** | **Excellent** (64-bit `win_amd64` wheel + native OpenCV/FFmpeg support; fast CPU execution) | Minimal footprint (`numpy`, `opencv-python`, `click`, `tqdm`); offline local processing | **INTEGRATED (`scenedetect>=0.6.4`, installed `0.7.4`)** — Powers shot segmentation and pacing telemetry in `video_reference_analyzer`. |
| **[`Chamanrajragu/purffle-shorts`](https://github.com/Chamanrajragu/purffle-shorts)** | ~155 stars · Focused Python + FFmpeg Shorts toolkit | Active (`v3.1.0`, recent 2026 commits, 29 pytest modules + CI) | **MIT** | **High** (Pure two-stage FFmpeg pipeline avoids high-RAM headless browsers) | Core ideas are clean (`shell=False`, PID tracking, Environment Doctor); we **reject** its `autopilot.py` auto-uploader and fragile `edge-tts` default | **ARCHITECTURAL PATTERNS ADAPTED (MIT Attribution)** — Two-stage FFmpeg scene normalization, subprocess cancellation registry, Environment Doctor, and Script Doctor rubric independently implemented in `editor/`, `config/doctor.py`, and `content/scripts.py`. |
| **[`darkzOGx/youtube-automation-agent`](https://github.com/darkzOGx/youtube-automation-agent)** | ~5,660+ stars · Popular Node.js YouTube workflow reference | Active (`v3.0.0`, frequent commits, 30+ open issues) | **MIT** | **Moderate** (Node + Playwright + monolithic 150 KB+ files duplicate our Python/FastAPI stack; paid video APIs by default) | Good governance ideas (human publish gate, source/claim provenance, outlier scoring); we **reject** paid Replicate/ElevenLabs defaults and telemetry | **DOMAIN PATTERNS PORTED TO PYTHON (MIT Attribution)** — 9-factor Opportunity Radar (`views / channel_median` outlier signal), source/claim provenance ledger, and 50-ID batched YouTube Data API v3 quota conservation implemented cleanly in Python/SQLAlchemy. |
| **[`promptslab/Promptify`](https://github.com/promptslab/Promptify)** | ~4,600+ stars · Structured LLM prompt templates & NLP pipelines | Low formal release cadence (1 tagged release; main-branch updates) | **Apache 2.0** | **High** (Pure Python, lightweight templating concepts) | Older dependency pins and cloud-API assumptions make direct `pip install promptify` undesirable alongside Pydantic v2 / FastAPI | **CONCEPTUAL PATTERNS ADAPTED (Zero Extra Runtime Dependency)** — Adopted structured Jinja-style `{{variable}}` slot extraction, schema-guided output contracts, model profiles, and prompt versioning natively in our `prompts/` engine without adding stale dependencies. |
| **[`f/prompts.chat`](https://github.com/f/prompts.chat)** *(formerly `awesome-chatgpt-prompts`)* | ~180,000+ stars / ~22,900+ forks · Largest open prompt catalog | Very active community PRs; Next.js + PostgreSQL self-hosted app | **MIT** (code) / **CC0 1.0** (prompts) | **Catalog format fits anywhere**; full Next.js + Postgres stack is unnecessary alongside our FastAPI + SQLite app | Prompt imports from community repositories must be treated as **untrusted text** (sanitized against control chars, oversized payloads, and secret leakage) | **SCHEMA & TAXONOMY ADAPTED (MIT / CC0-1.0 Compatible)** — Prompt Studio supports variable syntax (`{{variable}}`), categories/tags, favourites, model export formats, and safe JSON import/export compatible with curated prompt catalogs while authoring 21 domain-specific YouTube production templates natively. |
| **[`SYSTRAN/faster-whisper`](https://github.com/SYSTRAN/faster-whisper)** *(Alternative to `openai/whisper`)* | ~27,500+ stars · CTranslate2 Whisper engine | Active · `v1.2.1` | **MIT** | **Excellent** (4x faster and ~50% lower RAM than PyTorch `openai/whisper` via `compute_type="int8"` on Intel i7-1185G7 CPU) | Prebuilt `ctranslate2` + `onnxruntime` Windows wheels; weights cached on `D:\ai-video-studio-data\models\whisper` | **INTEGRATED (`faster-whisper>=1.1.0`, installed `1.2.1`)** — Paired with our new resumable Whisper Model Download Manager (`voice/whisper_manager.py`) and timestamp validator. |
| **[`encode/httpx`](https://github.com/encode/httpx)** *(Alternative to legacy `google-api-python-client` / `httplib2`)* | ~13,800+ stars · Modern async/sync HTTP client | Active (`0.29.0` installed) | **BSD 3-Clause** | **Excellent** (Pure Python + `httpcore`, native TLS truststore support) | Eliminates unmaintained `httplib2` surface; supports deterministic `MockTransport` testing and streaming chunked uploads | **INTEGRATED (`httpx>=0.27.0`)** — Powers RFC 8252 OAuth 2.0 PKCE flows, Google Drive v3 resumable chunked uploads (`uploadType=resumable`), and YouTube Data API v3 / Analytics API v2 clients. |
| **[`astral-sh/ruff`](https://github.com/astral-sh/ruff)** *(Alternative to Flake8 + Bandit + Black + isort)* | ~51,900+ stars · Rust-powered Python linter & security checker | Very active (`v0.17+`) | **MIT** | **Excellent** (Single native `win_amd64` binary wheel; lints entire repo in `<100 ms`) | Includes Flake8-Bandit (`S`) security rules for catching `shell=True`, hardcoded secrets, and unsafe deserialization | **INTEGRATED (`ruff>=0.8.0` in `[dev]`)** — Used in `scripts/doctor.ps1`, security auditing, and GitHub Actions CI. |

---

## 2. Windows Installer & Distribution Architecture Evaluation

We evaluated four Windows distribution approaches for `AI Video Studio`:

1. **PowerShell Lifecycle Suite (`scripts/*.ps1`) + `.cmd` / Desktop `.lnk` Launcher + Git Fast-Forward Updater (SELECTED):**
   - *Pros:* Zero binary bloat in Git, transparent and auditable by humans and AI coding agents (`AGENTS.md` / `CLAUDE.md`), preserves `D:\ai-video-studio-data` across updates, coordinates Python `.venv` + Node `frontend/dist` + WinGet `FFmpeg` + SQLite WAL backups + one-command rollback (`scripts/update.ps1 -Rollback`).
2. **PyInstaller / Briefcase Single-EXE Bundle (REJECTED):**
   - *Cons:* Fragile with `faster-whisper` (`ctranslate2`/`onnxruntime` DLLs), `opencv-python`, FFmpeg binaries, and Vite frontend assets; produces 500 MB+ unsigned executables that trigger Windows SmartScreen warnings and complicate incremental `git pull` updates.
3. **Docker Desktop / WSL2 Containerization (REJECTED FOR DEFAULT):**
   - *Cons:* Consumes 4–6 GB RAM idle on a 16 GB laptop, complicates Intel Iris Xe `h264_qsv` and Windows SAPI offline TTS hardware access, and violates our lean local-first Windows requirement.
4. **Inno Setup / MSI Wrapper (OPTIONAL FUTURE WRAPPER):**
   - *Verdict:* Unnecessary complexity when `powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1` already handles fresh setup, repair, shortcuts, and health verification deterministically.

---

## 3. Attribution & License Compliance Notice

- **PySceneDetect** (`Breakthrough/PySceneDetect`) — Copyright (C) Brandon Castellano, licensed under the **BSD 3-Clause License**.
- **faster-whisper** (`SYSTRAN/faster-whisper`) — Copyright (C) SYSTRAN, licensed under the **MIT License**.
- **FastAPI / Starlette / Pydantic / SQLAlchemy / HTTPX / Pillow / Ruff / React / Vite** — Used unmodified via PyPI/npm under their respective **MIT**, **BSD-3-Clause**, and **HPND** licenses.
- **Architectural & Domain Inspiration:** Pure-FFmpeg two-stage rendering, Environment Doctor, and Script Doctor concepts were informed by `Chamanrajragu/purffle-shorts` (**MIT License**). Opportunity Radar outlier discovery and claim-provenance concepts were informed by `darkzOGx/youtube-automation-agent` (**MIT License**). Prompt variable templating and library organization were informed by `promptslab/Promptify` (**Apache 2.0**) and `f/prompts.chat` (**MIT / CC0-1.0**). All code in `AI Video Studio` is authored specifically for this repository; zero unlicensed or All-Rights-Reserved third-party code (`prathameshp107/video-editing`) was copied.
