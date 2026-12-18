# CLAUDE.md — Claude Code Workspace Guide for AI Video Studio

Read [`AGENTS.md`](AGENTS.md) first for the full installation runbook, module map, and governance invariants.

## Quick Commands (Windows PowerShell)

- **Install or Repair on This Device:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -CreateDesktopShortcut
  ```
- **Run Health & Security Diagnostics:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\scripts\doctor.ps1
  .\.venv\Scripts\ruff.exe check .
  ```
- **Run Full Backend & Frontend Tests:**
  ```powershell
  .\.venv\Scripts\pytest.exe -v
  cd frontend && npm.cmd test && npm.cmd run build
  ```
- **Safe Update / Rollback:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1 -CheckOnly
  powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1
  powershell -ExecutionPolicy Bypass -File .\scripts\update.ps1 -Rollback
  ```

## Key Engineering Rules

1. **Additive Evolution Only:** Keep React 19 + TypeScript + Vite + FastAPI + SQLAlchemy 2.x + SQLite WAL + FFmpeg intact. Add new columns to `_ADDITIVE_MIGRATIONS` in `database/session.py` whenever extending existing tables.
2. **Private Storage Boundary:** Never read/write media outside `Settings.data_root` (`D:\ai-video-studio-data` by default). Use `_assert_inside_data_root` on any user-supplied file path.
3. **Subprocess & Token Safety:** Always pass argument arrays (`shell=False`) to `subprocess.run`/`Popen`. Keep OAuth client secrets and tokens inside `<DATA_ROOT>\config\` protected with `config.oauth.restrict_file_permissions`.
4. **Mandatory Human Approval:** Keep `ALLOW_AUTO_PUBLISH=false` permanent; every release package and 10-stage Prompt Studio production chain requires explicit human sign-off.
5. **Skill Parity:** Do not modify the 6 files in `.agents/skills/video-reference-analyzer/` unless simultaneously updating the global skill install, as `test_global_and_workspace_skill_match` enforces SHA-256 parity.
