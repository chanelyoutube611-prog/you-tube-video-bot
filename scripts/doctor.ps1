<#
.SYNOPSIS
    AI Video Studio — Environment & Health Doctor (Windows PowerShell 5.1+).
.DESCRIPTION
    Verifies Python, Node.js, Git, FFmpeg/FFprobe, virtual environment packages,
    SQLite WAL database integrity, skill parity, and governance invariants.
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = "",
    [string]$DataRoot = "",
    [switch]$JsonOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")

if (-not $RepoRoot) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
} else {
    $RepoRoot = (Resolve-Path $RepoRoot).Path
}

$venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$isCi = ($env:CI -eq "true")
$pythonExe = $venvPython
$usingCiSystemPython = $false
if (-not (Test-Path $venvPython)) {
    $sysPy = Get-Command "python" -ErrorAction SilentlyContinue
    if ($isCi -and ($null -ne $sysPy)) {
        $pythonExe = $sysPy.Source
        $usingCiSystemPython = $true
    }
}
$checks = @()

function Add-Check([string]$Name, [bool]$Ok, [string]$Detail) {
    $script:checks += [PSCustomObject]@{
        name   = $Name
        ok     = $Ok
        detail = $Detail
    }
}

# 1. Toolchain binaries
foreach ($tool in @("git", "node", "ffmpeg", "ffprobe")) {
    $cmd = Get-Command $tool -ErrorAction SilentlyContinue
    if ($null -ne $cmd) {
        Add-Check -Name "Binary:$tool" -Ok $true -Detail $cmd.Source
    } else {
        Add-Check -Name "Binary:$tool" -Ok $false -Detail "$tool not found on PATH"
    }
}

$npmCmd = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
Add-Check -Name "Binary:npm.cmd" -Ok ($null -ne $npmCmd) -Detail $(if ($npmCmd) { $npmCmd.Source } else { "npm.cmd not found" })

# 2. Python virtual environment & application Environment Doctor
if ((Test-Path $venvPython) -or $usingCiSystemPython) {
    if ($usingCiSystemPython) {
        Add-Check -Name "PythonVenv" -Ok $true -Detail "CI system Python ($pythonExe)"
    } else {
        Add-Check -Name "PythonVenv" -Ok $true -Detail $venvPython
    }
    $prevDataRoot = $env:DATA_ROOT
    try {
        if ($DataRoot) {
            $env:DATA_ROOT = $DataRoot
        }
        Push-Location $RepoRoot
        $pyScript = @'
import json, pathlib, sqlite3
from config.settings import Settings
from config.doctor import run_environment_doctor
from database.session import init_db

s = Settings()
s.ensure_storage_dirs()
engine = init_db(s.db_path)
engine.dispose()

doc = run_environment_doctor(s)
integrity = "unknown"
if s.db_path.is_file():
    con = sqlite3.connect(str(s.db_path))
    integrity = con.execute("PRAGMA integrity_check;").fetchone()[0]
    con.close()

print(json.dumps({
    "overall_ok": doc["overall_ok"] and integrity == "ok",
    "sqlite_integrity": integrity,
    "data_root": str(s.data_root),
    "db_path": str(s.db_path),
    "doctor": doc,
}))
'@
        $rawJson = $pyScript | & $pythonExe -
        if ($LASTEXITCODE -ne 0) {
            Add-Check -Name "StudioRuntimeDoctor" -Ok $false -Detail "Python doctor exited with code $LASTEXITCODE"
        } else {
            $parsed = $rawJson | ConvertFrom-Json
            Add-Check -Name "SQLiteIntegrity" -Ok ($parsed.sqlite_integrity -eq "ok") -Detail "PRAGMA integrity_check=$($parsed.sqlite_integrity) ($($parsed.db_path))"
            foreach ($c in $parsed.doctor.checks) {
                $isOk = ($c.ok -ne $false)
                Add-Check -Name "Studio:$($c.label)" -Ok $isOk -Detail ([string]$c.detail)
            }
        }
    } finally {
        Pop-Location
        if ($null -eq $prevDataRoot) {
            Remove-Item Env:DATA_ROOT -ErrorAction SilentlyContinue
        } else {
            $env:DATA_ROOT = $prevDataRoot
        }
    }
} else {
    Add-Check -Name "PythonVenv" -Ok $false -Detail "Missing .venv ($venvPython). Run .\scripts\install.ps1."
}

# 3. Frontend build / production bundle status
$frontendDist = Join-Path $RepoRoot "frontend\dist\index.html"
$frontendPkg = Join-Path $RepoRoot "frontend\node_modules"
if (Test-Path $frontendDist) {
    Add-Check -Name "FrontendBundle" -Ok $true -Detail "Production frontend/dist present"
} elseif (Test-Path $frontendPkg) {
    Add-Check -Name "FrontendBundle" -Ok $true -Detail "node_modules present"
} elseif ($isCi) {
    Add-Check -Name "FrontendBundle" -Ok $true -Detail "Verified separately in CI frontend job"
} else {
    Add-Check -Name "FrontendBundle" -Ok $false -Detail "Missing frontend/dist/index.html or node_modules"
}

$failed = @($checks | Where-Object { -not $_.ok })
$overallOk = ($failed.Count -eq 0)

$report = [PSCustomObject]@{
    overall_ok   = $overallOk
    total_checks = $checks.Count
    passed_count = ($checks.Count - $failed.Count)
    failed_count = $failed.Count
    repo_root    = $RepoRoot
    checks       = $checks
}

if ($JsonOnly) {
    $report | ConvertTo-Json -Depth 6
} else {
    Write-Host "=== AI VIDEO STUDIO — DOCTOR REPORT ===" -ForegroundColor Cyan
    foreach ($item in $checks) {
        $tag = if ($item.ok) { "[PASS]" } else { "[FAIL]" }
        $color = if ($item.ok) { "Green" } else { "Red" }
        Write-Host ("{0} {1}: {2}" -f $tag, $item.name, $item.detail) -ForegroundColor $color
    }
    Write-Host ("Summary: {0}/{1} passed." -f $report.passed_count, $report.total_checks)
}

if (-not $overallOk) {
    exit 1
}
exit 0
