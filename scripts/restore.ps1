<#
.SYNOPSIS
    AI Video Studio — Integrity-Verified SQLite Restore Script.
.DESCRIPTION
    Verifies optional SHA-256 manifest + `PRAGMA integrity_check == 'ok'` on a backup
    SQLite file, takes a safety snapshot of the current database, and atomically restores.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath,
    [string]$RepoRoot = "",
    [string]$DataRoot = "",
    [switch]$JsonOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $RepoRoot) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
} else {
    $RepoRoot = (Resolve-Path $RepoRoot).Path
}

$resolvedBackup = (Resolve-Path $BackupPath).Path
$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    $sysPy = Get-Command "python" -ErrorAction SilentlyContinue
    if (($env:CI -eq "true") -and ($null -ne $sysPy)) {
        $venvPython = $sysPy.Source
    } else {
        throw "Python virtual environment not found at $venvPython."
    }
}

$prevDataRoot = $env:DATA_ROOT
$prevBk = $env:AVS_RESTORE_PATH
try {
    if ($DataRoot) { $env:DATA_ROOT = $DataRoot }
    $env:AVS_RESTORE_PATH = $resolvedBackup

    Push-Location $RepoRoot
    $py = @'
import hashlib, json, os, pathlib
from config.settings import Settings
from database.backup import create_sqlite_backup, restore_sqlite_backup

s = Settings()
s.ensure_storage_dirs()
bk_file = pathlib.Path(os.environ["AVS_RESTORE_PATH"]).resolve()
manifest_candidate = bk_file.with_name(f"{bk_file.stem}_manifest.json")
if manifest_candidate.is_file():
    mf = json.loads(manifest_candidate.read_text(encoding="utf-8"))
    actual_sha = hashlib.sha256(bk_file.read_bytes()).hexdigest()
    if mf.get("sha256") and mf["sha256"] != actual_sha:
        raise RuntimeError(f"Backup SHA-256 mismatch against manifest ({actual_sha} != {mf['sha256']}).")

pre_safety = None
if s.db_path.is_file():
    pre_safety = create_sqlite_backup(s.db_path, s.db_path.parent / "backups")["backup_path"]

res = restore_sqlite_backup(bk_file, s.db_path)
res["pre_restore_safety_backup"] = pre_safety
print(json.dumps(res))
'@
    $raw = $py | & $venvPython -
    if ($LASTEXITCODE -ne 0) { throw "Database restore failed." }

    if ($JsonOnly) {
        Write-Output $raw
    } else {
        $info = $raw | ConvertFrom-Json
        Write-Host "Database restored cleanly (integrity=$($info.integrity_check)) -> $($info.restored_db_path)" -ForegroundColor Green
    }
} finally {
    Pop-Location
    if ($null -eq $prevDataRoot) { Remove-Item Env:DATA_ROOT -ErrorAction SilentlyContinue } else { $env:DATA_ROOT = $prevDataRoot }
    if ($null -eq $prevBk) { Remove-Item Env:AVS_RESTORE_PATH -ErrorAction SilentlyContinue } else { $env:AVS_RESTORE_PATH = $prevBk }
}
exit 0
