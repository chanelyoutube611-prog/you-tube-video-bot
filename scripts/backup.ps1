<#
.SYNOPSIS
    AI Video Studio — Online WAL-Safe SQLite & Prompt Library Backup Script.
.DESCRIPTION
    Creates an atomic online SQLite backup (`sqlite3.Connection.backup()`), exports
    custom Prompt Studio templates, verifies `PRAGMA integrity_check`, and writes a
    SHA-256 manifest without touching active render jobs.
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = "",
    [string]$DataRoot = "",
    [string]$OutputDir = "",
    [string]$Label = "manual",
    [switch]$JsonOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $RepoRoot) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
} else {
    $RepoRoot = (Resolve-Path $RepoRoot).Path
}

$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    $sysPy = Get-Command "python" -ErrorAction SilentlyContinue
    if (($env:CI -eq "true") -and ($null -ne $sysPy)) {
        $venvPython = $sysPy.Source
    } else {
        throw "Python virtual environment not found at $venvPython. Run .\scripts\install.ps1 first."
    }
}

$prevDataRoot = $env:DATA_ROOT
$prevOutDir = $env:AVS_BACKUP_OUT
$prevLabel = $env:AVS_BACKUP_LABEL
try {
    if ($DataRoot) { $env:DATA_ROOT = $DataRoot }
    if ($OutputDir) { $env:AVS_BACKUP_OUT = $OutputDir }
    $env:AVS_BACKUP_LABEL = $Label

    Push-Location $RepoRoot
    $py = @'
import hashlib, json, os, pathlib
from datetime import datetime, timezone
from config.settings import Settings
from database.backup import create_sqlite_backup
from database.session import create_session_factory, init_db
from prompts import export_prompt_library_json

s = Settings()
s.ensure_storage_dirs()
db_path = s.db_path
if not db_path.is_file():
    eng = init_db(db_path)
    eng.dispose()

out_dir = pathlib.Path(os.environ.get("AVS_BACKUP_OUT") or (db_path.parent / "backups")).resolve()
out_dir.mkdir(parents=True, exist_ok=True)
bk = create_sqlite_backup(db_path, out_dir)
bk_file = pathlib.Path(bk["backup_path"])
sha = hashlib.sha256(bk_file.read_bytes()).hexdigest()

eng = init_db(db_path)
SessionLocal = create_session_factory(eng)
with SessionLocal() as db:
    prompts_export = export_prompt_library_json(db, include_builtins=True)
eng.dispose()

stamp = bk_file.stem
prompts_path = out_dir / f"{stamp}_prompts.json"
prompts_path.write_text(json.dumps(prompts_export, indent=2), encoding="utf-8")

manifest = {
    "schema": "ai_video_studio_backup_v1",
    "label": os.environ.get("AVS_BACKUP_LABEL", "manual"),
    "created_at": datetime.now(timezone.utc).isoformat(),
    "backup_path": str(bk_file),
    "prompts_export_path": str(prompts_path),
    "sha256": sha,
    "size_bytes": bk["size_bytes"],
    "integrity_check": bk["integrity_check"],
}
manifest_path = out_dir / f"{stamp}_manifest.json"
manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
manifest["manifest_path"] = str(manifest_path)
print(json.dumps(manifest))
'@
    $raw = $py | & $venvPython -
    if ($LASTEXITCODE -ne 0) { throw "SQLite backup failed." }

    if ($JsonOnly) {
        Write-Output $raw
    } else {
        $info = $raw | ConvertFrom-Json
        Write-Host "Backup created & verified (integrity=$($info.integrity_check)):" -ForegroundColor Green
        Write-Host "  SQLite Snapshot : $($info.backup_path)"
        Write-Host "  Prompts Snapshot: $($info.prompts_export_path)"
        Write-Host "  SHA-256         : $($info.sha256)"
    }
} finally {
    Pop-Location
    if ($null -eq $prevDataRoot) { Remove-Item Env:DATA_ROOT -ErrorAction SilentlyContinue } else { $env:DATA_ROOT = $prevDataRoot }
    if ($null -eq $prevOutDir) { Remove-Item Env:AVS_BACKUP_OUT -ErrorAction SilentlyContinue } else { $env:AVS_BACKUP_OUT = $prevOutDir }
    if ($null -eq $prevLabel) { Remove-Item Env:AVS_BACKUP_LABEL -ErrorAction SilentlyContinue } else { $env:AVS_BACKUP_LABEL = $prevLabel }
}
exit 0
