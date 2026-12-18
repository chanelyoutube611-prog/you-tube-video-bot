# AI Video Studio (`v1.1.0`)

An independent, modular, local-first AI-assisted YouTube production platform engineered for a **€0/month additional budget** on standard Windows hardware—complete with **Prompt Studio**, **anti-leakage Opportunity Radar backtesting**, **offline Windows SAPI + CPU `int8` Whisper**, **two-stage FFmpeg `16:9` & `9:16` rendering**, and **mandatory human publish approval**.

---

## Quick Install (Windows 10 / 11)

### With Any AI Coding Agent (Antigravity, Claude Code, Codex)
Clone this repository and tell your agent:
> **"Read AGENTS.md and install AI Video Studio on this device."**

### Manual One-Command PowerShell Install
```powershell
git clone https://github.com/chanelyoutube611-prog/you-tube-video-bot.git D:\ai-video-studio
Set-Location "D:\ai-video-studio"
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -AutoInstallDeps -CreateDesktopShortcut
```
See [`INSTALLATION.md`](INSTALLATION.md) for full setup, update, backup, rollback, and uninstall instructions.

---

## Complete 17-Page Studio Interface

1. **Overview Dashboard:** Live SQLite KPIs, 16-stage production funnel, resource snapshot, and project selector.
2. **Opportunity Radar:** 9-factor evidence-based niche & topic discovery (`2.5x` outlier signal with confidence & missing-data disclosure).
3. **Historical Backtesting:** Point-in-time (`PointInTimeFeatureRow`) walk-forward and chronological split evaluation comparing Opportunity Radar against Random and Simple Views/Median baselines on labelled synthetic or imported real YouTube historical snapshots.
4. **Research Workspace:** Primary source collection, credibility scoring, claim extraction, fact verification, and citations.
5. **Script Studio:** 5 storytelling frameworks, hooks, scene beats, B-roll instructions, manual editing, and Script Doctor rubric scoring.
6. **Video Reference Analyzer:** Integrated `video_reference_analyzer` module & skill (`PySceneDetect` shot cuts, Pillow contact sheets, recipes, blueprints, plus 6-file historical transfer importer).
7. **Prompt Studio (`NEW in v1.1`):** 21-category YouTube prompt library, `{{niche}}` / `{{target_audience}}` / `{{video_length}}` / `{{tone}}` / `{{language}}` / `{{platform}}` live preview, immutable version history & restore, offline rubric testing, A/B comparison, 10-stage human-approved production chains, Agent Instruction Generator, JSON import/export, and multi-model exporters (**Antigravity, Claude, Codex, Gemini, Local**).
8. **Asset Library:** Rights-verified video/image/audio inventory, procedural FFmpeg B-roll/BGM generator, and commercial-use licensing enforcement.
9. **AI Narration Studio:** Zero-cost offline Windows SAPI (`System.Speech`) WAV TTS, personal voice recording upload, phonetic pronunciation lexicon, and `.srt`/`.vtt` subtitles.
10. **Video Production Studio:** Multi-scene `16:9` & `9:16` timeline assembly, Pillow RGBA overlays, narration + ducked BGM mix, FFmpeg `h264_qsv`/`libx264` rendering, job cancellation, and `ffprobe` + full-frame decode + A/V sync QA.
11. **Shorts Factory:** Hook candidate detection, `9:16` vertical reframing (`blur_pad`, `center`, `top_focus`), safe-margin captions, and MP4 + `.srt` export.
12. **Thumbnail Studio:** 4 deterministic `1280x720` Pillow brand templates with instant PNG preview.
13. **Publishing Center:** YouTube SEO metadata validation, release manifest packaging, OAuth PKCE readiness, and mandatory **Human Publish Approval Gate** (`ALLOW_AUTO_PUBLISH=false`).
14. **YouTube Analytics:** Channel performance snapshots, authorized YouTube Data API v3 / Analytics API v2 sync, Long-Form vs. Shorts comparison, and topic leaderboard.
15. **AI Agents Control Center:** 17 specialist logical roles (including Research, Niche Analyst, YouTube Data Analyst, Scriptwriter, Fact Checker, Storytelling, Narration, Video Editor, Thumbnail, SEO, Asset & Licensing, QA, and Release & DevOps) with deterministic fast-paths and SHA-256 deduplication caching.
16. **Resource & Usage Monitor:** Google AI Pro 200-unit monthly budget guard (80% warning, 100% hard-stop), hardware-detecting Colab GPU batch `.ipynb` export + `colab_results_bundle.json` return importer, and user-approved archival sync (`local_mirror` & OAuth `google_drive` resumable chunked uploads with conflict policies).
17. **System Health & Settings:** Environment Doctor, Whisper CPU `int8` Model Download Manager (progress, cancel, retry), active job cancellation, and online WAL-safe SQLite backup/restore.

---

## Storage Architecture

| Location | Contents | In Git? |
| :--- | :--- | :---: |
| `D:\ai-video-studio\` | Application source code, tests, docs, `.agents/skills/`, PowerShell lifecycle scripts, CI workflows | **Yes** |
| `D:\ai-video-studio-data\` | Media, private voice recordings, renders, Whisper models, OAuth tokens (`icacls` user-only), SQLite DB & backups | **No (Strictly Outside Git)** |

---

## Launching, Updating & Testing

```powershell
# Launch Backend (http://127.0.0.1:8000) & Frontend (http://127.0.0.1:5173)
.\start-studio.cmd

# Safe GitHub Update (creates pre-update SQLite backup automatically) & Rollback
powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1 -CheckOnly
powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1 -Rollback

# Run Automated Verification Suites
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\pytest.exe -v
Set-Location .\frontend; npm.cmd test; npm.cmd run build; Set-Location ..
```

---

## Documentation Index

- [`AGENTS.md`](AGENTS.md) & [`CLAUDE.md`](CLAUDE.md) — Universal AI coding agent onboarding & installation guides
- [`INSTALLATION.md`](INSTALLATION.md) — Windows installation, OAuth setup, update, backup, rollback & uninstall guide
- [`SECURITY.md`](SECURITY.md) & [`docs/SECURITY.md`](docs/SECURITY.md) — OAuth PKCE, ACLs, path traversal, subprocess & privacy controls
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — Additive migration, testing & public-repo hygiene rules
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — System architecture & storage boundaries
- [`docs/THIRD_PARTY_EVALUATION.md`](docs/THIRD_PARTY_EVALUATION.md) — Open-source evaluation, Windows installer trade-offs & license attribution
- [`docs/API_REFERENCE.md`](docs/API_REFERENCE.md) & [`docs/DATABASE_SCHEMA.md`](docs/DATABASE_SCHEMA.md) — REST endpoints & SQLite WAL tables
- [`docs/VIDEO_PIPELINE.md`](docs/VIDEO_PIPELINE.md) — Two-stage FFmpeg renderer, narration, Whisper subtitles & decode QA
- [`docs/OPPORTUNITY_RADAR.md`](docs/OPPORTUNITY_RADAR.md) & [`docs/OPPORTUNITY_RADAR_BACKTEST_REPORT.md`](docs/OPPORTUNITY_RADAR_BACKTEST_REPORT.md) — Niche scoring & leakage-proof backtest results
- [`docs/GOOGLE_AI_PRO_OPTIMIZATION.md`](docs/GOOGLE_AI_PRO_OPTIMIZATION.md) — 200-unit monthly budget, specialist agents, Colab bridge & Drive sync
- [`docs/IMPLEMENTATION_REPORT.md`](docs/IMPLEMENTATION_REPORT.md) & [`docs/TEST_REPORT.md`](docs/TEST_REPORT.md) — Engineering & verification reports
- [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) & [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) — Operator walkthrough & honest external boundaries
- [`docs/RESOURCE_TRANSFER_CHECKLIST.md`](docs/RESOURCE_TRANSFER_CHECKLIST.md) — 6-file historical report/preset transfer checklist
