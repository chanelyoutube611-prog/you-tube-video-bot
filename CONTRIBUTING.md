# Contributing to AI Video Studio

Thank you for helping improve **AI Video Studio**. All contributions must preserve our local-first, zero-mandatory-cost, privacy-safe architecture.

---

## 1. Core Architectural Commitments

1. **Additive, Backward-Compatible Changes:** Do not replace React 19, TypeScript, Vite, FastAPI, SQLAlchemy 2.x, SQLite WAL, or FFmpeg. When adding columns to existing SQLite tables, register them in `_ADDITIVE_MIGRATIONS` inside [`database/session.py`](database/session.py) so existing user databases upgrade automatically without data loss.
2. **Zero Mandatory Paid Dependencies:** Features must work offline or with free open-source tools by default. Optional external APIs must sit behind clean adapter interfaces and never auto-enable billing.
3. **Human-in-the-Loop Publishing Invariant:** Never weaken or bypass `ALLOW_AUTO_PUBLISH=false` (`config/settings.py` and `publishing/gate.py`).
4. **Storage Separation:** Keep test fixtures synthetic and ephemeral (`tmp_path`). Never commit media files, model weights, SQLite `.db` files, `.env` files, or OAuth credentials.
5. **Public-Repo Zero-PII Hygiene:** Never commit personal Windows paths (`C:\Users\<username>\...`), emails, or account tokens in code or Markdown docs—use `%USERPROFILE%` or `$env:USERPROFILE`.

---

## 2. Development & Verification Workflow

1. Create a focused feature branch off `main`:
   ```powershell
   git checkout -b feat/your-feature-name
   ```
2. Run the linter and full backend test suite:
   ```powershell
   .\.venv\Scripts\ruff.exe check .
   .\.venv\Scripts\pytest.exe -v
   ```
3. Run frontend typechecking, tests, and production bundle verification:
   ```powershell
   Set-Location .\frontend
   npm.cmd run typecheck
   npm.cmd test
   npm.cmd run build
   Set-Location ..
   ```
4. Verify Windows lifecycle scripts:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\doctor.ps1
   ```
5. Inspect staged files (`git diff --cached --name-status`) to confirm zero secrets, PII, or binary media are staged before committing.
