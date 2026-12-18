# Google AI Pro Resource Optimization & Multi-Agent Governance

This document records the **verified** capabilities vs. **user-reported / interactive** subscription benefits of Google AI Pro and how AI Video Studio uses them under a strict **€0/month additional spend** rule.

---

## 1. Verified vs. Reported Subscription Benefits

| Resource | Verified Status on Machine | Programmatic Access? | Implementation in AI Video Studio |
| :--- | :--- | :--- | :--- |
| **Google Antigravity Interactive AI** (Gemini 4 models) | **Verified Active** (`Antigravity 2.41.3`) | Interactive in Antigravity | Reserved for high-leverage creative synthesis, deep niche reasoning, script refinement, and visual reference blueprints. |
| **Local Hardware** (`i7-1185G7` 4C/8T, `16 GB RAM`, `Intel Iris Xe`, `~145.6 GB` free on `D:`) | **Verified Active** | Direct local Python / FFmpeg / SAPI | Primary zero-cost runtime for `ffprobe`, `PySceneDetect`, Pillow thumbnails/overlays, Windows SAPI offline TTS, SQLite WAL, historical backtesting, `faster-whisper` CPU `int8`, and FFmpeg `h264_qsv`/`libx264` rendering. |
| **Standalone Gemini Developer API** | **Not Configured** (`GEMINI_API_KEY` unset) | Optional adapter only (`AI_PROVIDER=manual` default) | Google AI Pro does **not** grant unlimited standalone Gemini Developer API calls. Billing is never activated. |
| **Cloud GPU (Reported: 96 GB GPU via Google Colab)** | **Interactive Browser Runtime Only** | **Not an always-on REST server** | Colab sessions require interactive Google sign-in, enforce idle/session timeouts, and use ephemeral VM disks. Implemented via **`POST /api/resources/colab-bundle`** (`config/resources.py:export_colab_batch_notebook`), which generates a ready-to-upload `.ipynb` notebook for optional heavy batch jobs (`faster-whisper` GPU transcription & contact-sheet batch extraction). |
| **Monthly AI Allowance (Reported: 200 units/month)** | **Enforced Locally in SQLite** | Estimated units tracked on every run; actual units recorded separately when provider telemetry exists | Implemented in `intelligence/budget.py` (`ResourceQuotaConfig` + `AIUsageRecord`): SHA-256 prompt deduplication cache, configurable warning threshold (`80%` = 160 units), hard-stop (`100%` = 200 units), and zero automatic top-ups. |
| **Cloud Storage (Reported: 5 TB Google One / Google Drive)** | **Not Pre-Connected Locally** (Drive for Desktop not installed; `gdrive_credentials.json` absent) | User-controlled archival sync (`media/cloud_sync.py`) | SQLite DB and active editing scratch stay local on `D:\ai-video-studio-data`. Archival sync supports immediate `local_mirror` backup (e.g. external drive or mounted Drive folder) and user-authorized `google_drive` OAuth readiness, with SHA-256 deduplication, retry tracking, progress telemetry, restore verification, and a default block against uploading private voice recordings. |

---

## 2. 13 Logical Specialist Agent Roles (`intelligence/orchestrator.py`)

Instead of running 13 continuously active LLMs, AI Video Studio implements 13 specialist logical roles routed to the **lowest-cost capable execution tier**:

| # | Role Key | Tier | Est. AI Units | Core Responsibility |
| :--- | :--- | :--- | :---: | :--- |
| 1 | `orchestrator` | Deterministic Python | `0.0` | Project stage readiness audit, budget inspection & workflow routing |
| 2 | `niche_analyst` | Deterministic Python | `0.0` | 9-factor Opportunity Radar scoring, outlier math & confidence disclosure |
| 3 | `fact_checker` | Deterministic Python | `0.0` | Matches extracted script claims against verified `ResearchSource` citations |
| 4 | `video_editor` | Deterministic Python | `0.0` | Builds & validates JSON Edit Plans (`edit-plan.schema.json`) and asset rights |
| 5 | `seo` | Deterministic Python | `0.0` | Validates YouTube title/description/tag bounds, hooks & chapter timestamps |
| 6 | `qa` | Deterministic Python | `0.0` | Verifies `ffprobe` streams, resolution, A/V sync delta & full-frame decode |
| 7 | `analytics` | Deterministic Python | `0.0` | Computes channel medians, Shorts vs Long-Form lift & topic leaderboards |
| 8 | `narration` | Local CPU / Windows SAPI | `0.0` | Applies pronunciation dictionary, synthesizes WAV & builds `.srt` captions |
| 9 | `shorts` | Local CPU / FFmpeg | `0.0` | Scores transcript hook moments & prepares `9:16` vertical reframing specs |
| 10 | `research` | Budget-Guarded AI / Local Structured | `1.0` | Topic framing, audience pain-point synthesis & research summary generation |
| 11 | `scriptwriter` | Budget-Guarded AI / Local Structured | `2.0` | Original hook variants, 5-framework scripts & visual B-roll directions |
| 12 | `storyboard` | Budget-Guarded AI / Local Structured | `1.0` | Scene-by-scene pacing beats, lower-thirds & visual composition planning |
| 13 | `thumbnail` | Budget-Guarded AI / Local Structured | `1.0` | High-contrast thumbnail concepts, focal hierarchy & 3-4 word hook text |

> **Zero-Cost Local Mode Note:** When `AI_PROVIDER=manual`, even the 4 creative roles execute locally via structured template synthesis while logging transparent estimated vs. actual (`0.0` external API) usage and exercising the 200-unit budget & SHA-256 cache guardrails.

---

## 3. Resource & Usage Monitor Controls

All telemetry is surfaced in the **Resource & Usage Monitor** and **AI Agents Control Center** pages:
- **Verified vs. Estimated Distinction:** Explicitly separates verified local telemetry (CPU, RAM, free disk on `D:`, actual `0.0` billed API cost) from user-configured 200-unit monthly budget estimates.
- **Deduplication Cache:** Repeated identical agent tasks return cached JSON outputs with `cache_hit=True` and `0.0` unit consumption.
- **Hard-Stop Enforcement:** Any request whose estimated cost would exceed `monthly_unit_budget` is rejected (`HTTP 429` / `BudgetExceededError`) before execution.
