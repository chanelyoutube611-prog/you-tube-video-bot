<#
.SYNOPSIS
    AI Video Studio — Installed Production Launcher (Zero-Write inside Program Files).
.DESCRIPTION
    Starts the FastAPI backend (which serves the built frontend/dist production bundle at /)
    using the installed Python virtual environment without running Vite or npm run dev.
    Routes all runtime caches, logs, temp files, and SQLite databases to DATA_ROOT.
#>
[CmdletBinding()]
param(
    [string]$AppRoot = "",
    [string]$DataRoot = "",
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [switch]$NoBrowser,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")

if (-not $AppRoot) {
    $AppRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
} else {
    $AppRoot = (Resolve-Path $AppRoot).Path
}

# Read DATA_ROOT from .env if present (never modifying .env)
$envFile = Join-Path $AppRoot ".env"
if (-not $DataRoot -and (Test-Path $envFile)) {
    foreach ($line in (Get-Content -Path $envFile -Encoding UTF8)) {
        if ($line -match "^\s*DATA_ROOT\s*=\s*(.+?)\s*$") {
            $DataRoot = $Matches[1].Trim().Trim('"').Trim("'")
            break
        }
    }
}
if (-not $DataRoot) {
    if ($env:DATA_ROOT) {
        $DataRoot = $env:DATA_ROOT
    } elseif (Test-Path "D:\ai-video-studio-data") {
        $DataRoot = "D:\ai-video-studio-data"
    } elseif (Test-Path "D:\") {
        $DataRoot = "D:\ai-video-studio-data"
    } else {
        $DataRoot = Join-Path $env:LOCALAPPDATA "AI Video Studio Data"
    }
}

$venvPython = Join-Path $AppRoot ".venv\Scripts\python.exe"
$distIndex = Join-Path $AppRoot "frontend\dist\index.html"
$appUrl = "http://${BindHost}:${Port}"
$healthUrl = "$appUrl/api/health"

if ($DryRun) {
    [PSCustomObject]@{
        mode         = "production"
        app_root     = $AppRoot
        data_root    = $DataRoot
        python_exe   = $venvPython
        dist_index   = $distIndex
        dist_present = (Test-Path $distIndex)
        app_url      = $appUrl
        uses_vite    = $false
    } | ConvertTo-Json -Depth 4
    exit 0
}

if (-not (Test-Path $venvPython)) {
    throw "Installed Python virtual environment not found at '$venvPython'. Re-run scripts\install.ps1 or AI-Video-Studio-Setup.exe."
}
if (-not (Test-Path $distIndex)) {
    throw "Built production frontend not found at '$distIndex'. Run 'npm.cmd run build' in frontend\ or repair installation."
}

# Ensure runtime temp/log directories exist inside DATA_ROOT (never inside Program Files)
$runtimeTemp = Join-Path $DataRoot "temp"
$pycacheDir = Join-Path $runtimeTemp "pycache"
New-Item -ItemType Directory -Path $runtimeTemp, $pycacheDir -Force | Out-Null

$env:APP_ENV = "production"
$env:DATA_ROOT = $DataRoot
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONPYCACHEPREFIX = $pycacheDir
$env:TEMP = $runtimeTemp
$env:TMP = $runtimeTemp
$env:PYTHONPATH = $AppRoot

# Check if backend is already serving
$alreadyRunning = $false
try {
    $resp = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
    if ($resp.status -eq "ok") {
        $alreadyRunning = $true
    }
} catch {
    $alreadyRunning = $false
}

if (-not $alreadyRunning) {
    # Launch Uvicorn with WorkingDirectory = DataRoot so zero files are ever written in Program Files
    Start-Process -FilePath $venvPython `
        -ArgumentList @("-m", "uvicorn", "backend.main:app", "--host", $BindHost, "--port", "$Port") `
        -WorkingDirectory $DataRoot `
        -WindowStyle Minimized | Out-Null

    $deadline = (Get-Date).AddSeconds(25)
    $ready = $false
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 400
        try {
            $resp = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
            if ($resp.status -eq "ok") {
                $ready = $true
                break
            }
        } catch {
            # keep polling until backend finishes startup
        }
    }
    if (-not $ready) {
        throw "AI Video Studio backend did not become ready at $healthUrl within 25 seconds. Check logs in '$DataRoot\temp\logs'."
    }
}

if (-not $NoBrowser) {
    Start-Process $appUrl | Out-Null
}
exit 0
