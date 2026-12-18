# Google AI Pro Resource Optimization & Multi-Agent Governance

This document records the **verified** capabilities vs. **user-reported / interactive** subscription benefits of Google AI Pro and how AI Video Studio uses them safely under a **€0/month additional spend** rule.

---

## 1. Verified vs. Reported Subscription Benefits

| Resource | Status | Programmatic Access? | Architectural Decision |
| :--- | :--- | :--- | :--- |
| **Google Antigravity Interactive AI** (Gemini 4 Neon, Carbon, Hydrogen, Orchestrator) | **Verified Active** | Interactive in Antigravity | Use for high-value reasoning: complex niche synthesis, original scripting, visual analysis, and blueprint design. |
| **Local Hardware** (i7-1185G7 4C/8T, 16 GB RAM, Intel Iris Xe, 145 GB free on `D:`) | **Verified Active** | Direct local Python/FFmpeg | Primary engine for `ffprobe`, `PySceneDetect`, Pillow contact sheets, SQLite, outlier math, short CPU `int8` Whisper, and FFmpeg QSV/`libx264` rendering. |
| **Standalone Gemini Developer API** | **Not Configured** | Only if user sets `GEMINI_API_KEY` | Google AI Pro does **not** grant unlimited standalone API quota. Billing is never enabled automatically. |
| **Cloud GPU (Reported: 96 GB GPU via Google Colab)** | **Reported / Interactive Only** | **Not an always-on REST server** | Google Colab sessions require interactive browser auth, have idle/duration timeouts, ephemeral local disk, and dynamic GPU assignment (T4/L4/A100/96 GB class). Treat strictly as an optional batch-offload handoff for heavy jobs (e.g., batch `whisper large-v3`). |
| **Monthly AI Units (Reported: 200 units/month)** | **Reported / Tracked Locally** | Estimated locally; actual only when provider reports | Managed by `intelligence/budget.py` (`ResourceQuotaConfig` + `AIUsageRecord`). Records estimated and actual consumption separately, caches repeated requests via SHA-256, warns at 80%, hard-stops at 100%, and **never buys extra units**. |
| **Cloud Storage (Reported: 5 TB Google One / Google Drive)** | **Not Connected Locally** (`Google Drive for Desktop` not installed; no Drive plugin connected) | Optional user-controlled sync (`media/cloud_sync.py`) | Keep SQLite DB and active editing scratch local on `D:\ai-video-studio-data`. Support verified archival sync (`local_mirror` for mounted Drive/external backup, or future `google_drive` OAuth/plugin) with progress tracking, SHA-256 dedup, retries, restore verification, and a hard block against uploading private voice recordings unless explicitly enabled. |

---

## 2. 13 Logical Specialist Agent Roles (`intelligence/orchestrator.py`)

Rather than running 13 continuously active AI models, AI Video Studio models 13 logical specialist roles routed to the **cheapest suitable tier**:

- **Zero-Unit Deterministic Python Tier (`0` AI units):** `orchestrator` (budget & status audits), `niche_analyst` (outlier ratio & composite scoring), `fact_checker` (claim-to-verified-source enforcement), `video_editor` (JSON EDL schema & rights validation), `seo` (YouTube title/description/tag bounds validation), `qa` (`ffprobe`/full-frame decode integrity), `analytics` (stats aggregation).
- **Local CPU Tier (`0` AI units):** `narration` (personal recording spec & optional local `piper-tts`), `shorts` (CPU `int8` Whisper timing + local reframing).
- **Budget-Guarded AI Tier (interactive Antigravity / opt-in provider):** `research`, `scriptwriter`, `storyboard`, `thumbnail`.

Every invocation checks the SHA-256 deduplication cache first, checks `BudgetManager` before spending any estimated units, persists an `AgentExecutionRun` + `AIUsageRecord` row in SQLite, and surfaces live activity, cache hits, failed/blocked requests, and warnings in the **Resource Control** tab of the web dashboard.
