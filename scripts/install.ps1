<#
.SYNOPSIS
    AI Video Studio — Windows Installer & Repair Script.
.DESCRIPTION
    Detects (and optionally installs via WinGet) Python 3.12, Node.js LTS, Git, and FFmpeg,
    creates/repairs .venv, installs Python & frontend dependencies, initializes private storage
    and the SQLite WAL database (with Prompt Studio templates), creates start-studio.cmd and
    an optional Desktop shortcut, and runs Environment Doctor verification.
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = "",
    [string]$DataRoot = "",
    [switch]$AutoInstallDeps,
    [switch]$Repair,
    [switch]$CreateDesktopShortcut,
    [switch]$SkipPackageInstall,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")

if (-not $RepoRoot) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
} else {
    $RepoRoot = (Resolve-Path $RepoRoot).Path
}

if (-not $DataRoot) {
    if (Test-Path "D:\") {
        $DataRoot = "D:\ai-video-studio-data"
    } else {
        $DataRoot = Join-Path $env:USERPROFILE "ai-video-studio-data"
    }
}

if (-not $DryRun) {
    Write-Host "=== AI Video Studio Installer (v1.1.0) ===" -ForegroundColor Cyan
    Write-Host "Repository Root : $RepoRoot"
    Write-Host "Private DataRoot: $DataRoot"
}

# 1. Dependency Detection
$missingTools = @()
$wingetMap = @{
    "git"    = "Git.Git"
    "python" = "Python.Python.3.12"
    "node"   = "OpenJS.NodeJS.LTS"
    "ffmpeg" = "Gyan.FFmpeg"
}

$pyLauncher = Get-Command "py" -ErrorAction SilentlyContinue
$pythonCmd = Get-Command "python" -ErrorAction SilentlyContinue
if (($null -eq $pyLauncher) -and ($null -eq $pythonCmd)) {
    $missingTools += "python"
}
foreach ($bin in @("git", "node", "ffmpeg")) {
    if ($null -eq (Get-Command $bin -ErrorAction SilentlyContinue)) {
        $missingTools += $bin
    }
}

if ($missingTools.Count -gt 0) {
    if (-not $DryRun) {
        Write-Host "Missing system dependencies: $($missingTools -join ', ')" -ForegroundColor Yellow
    }
    if ($AutoInstallDeps -and -not $DryRun) {
        $winget = Get-Command "winget" -ErrorAction SilentlyContinue
        if ($null -eq $winget) {
            throw "WinGet is not available to auto-install: $($missingTools -join ', ')."
        }
        foreach ($m in $missingTools) {
            $pkgId = $wingetMap[$m]
            Write-Host "Installing $pkgId via WinGet..." -ForegroundColor Cyan
            & winget install --id $pkgId -e --accept-package-agreements --accept-source-agreements
        }
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
    } elseif (-not $DryRun) {
        throw "Install missing tools ($($missingTools -join ', ')) or re-run with -AutoInstallDeps."
    }
}

if ($DryRun) {
    $plan = [PSCustomObject]@{
        mode                    = $(if ($Repair) { "repair" } else { "install" })
        dry_run                 = $true
        repo_root               = $RepoRoot
        data_root               = $DataRoot
        missing_tools           = $missingTools
        create_desktop_shortcut = [bool]$CreateDesktopShortcut
    }
    $plan | ConvertTo-Json -Depth 4
    exit 0
}

# 2. Private storage directories & .env configuration (never overwrites existing .env)
$subDirs = @(
    $DataRoot,
    (Join-Path $DataRoot "config"),
    (Join-Path $DataRoot "media-sources"),
    (Join-Path $DataRoot "recordings"),
    (Join-Path $DataRoot "renders"),
    (Join-Path $DataRoot "temp"),
    (Join-Path $DataRoot "models\huggingface"),
    (Join-Path $DataRoot "models\whisper"),
    (Join-Path $DataRoot "models\tts"),
    (Join-Path $DataRoot "db\backups")
)
foreach ($d in $subDirs) {
    if (-not (Test-Path $d)) {
        New-Item -ItemType Directory -Path $d -Force | Out-Null
    }
}

$envFile = Join-Path $RepoRoot ".env"
$envExample = Join-Path $RepoRoot ".env.example"
if ((-not (Test-Path $envFile)) -and (Test-Path $envExample)) {
    $rawEnv = Get-Content -Path $envExample -Raw -Encoding UTF8
    $escapedRoot = $DataRoot.Replace("\", "\\")
    $configuredEnv = $rawEnv -replace "D:\\\\ai-video-studio-data|D:\\ai-video-studio-data", $DataRoot
    Set-Content -Path $envFile -Value $configuredEnv -Encoding UTF8
    Write-Host "Created local .env pointing to $DataRoot (excluded from Git)." -ForegroundColor Green
}

# 3. Python virtual environment (.venv)
$venvDir = Join-Path $RepoRoot ".venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"
if ($Repair -and (Test-Path $venvDir) -and (-not $SkipPackageInstall)) {
    Write-Host "Repair mode: refreshing Python virtual environment..." -ForegroundColor Yellow
}
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating Python virtual environment at $venvDir..." -ForegroundColor Cyan
    if ($null -ne $pyLauncher) {
        & py -3.12 -m venv $venvDir
        if ($LASTEXITCODE -ne 0) { & py -3 -m venv $venvDir }
    } else {
        & python -m venv $venvDir
    }
    if ($LASTEXITCODE -ne 0) { throw "Failed to create Python virtual environment." }
}

if (-not $SkipPackageInstall) {
    Push-Location $RepoRoot
    try {
        & $venvPython -m pip install --upgrade pip
        & $venvPython -m pip install -e ".[dev]"
        if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed." }
    } finally {
        Pop-Location
    }

    # 4. Node frontend dependencies & production build (skip if production frontend/dist already bundled)
    $frontendDir = Join-Path $RepoRoot "frontend"
    $distIndex = Join-Path $frontendDir "dist\index.html"
    if (-not (Test-Path $distIndex)) {
        Push-Location $frontendDir
        try {
            & npm.cmd install
            if ($LASTEXITCODE -ne 0) { throw "npm.cmd install failed." }
            & npm.cmd run build
            if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed." }
        } finally {
            Pop-Location
        }
    } else {
        Write-Host "Using bundled production frontend at $distIndex." -ForegroundColor Green
    }
}

# 5. Initialize SQLite WAL schema & seed Prompt Studio built-ins
Push-Location $RepoRoot
$prevDataRoot = $env:DATA_ROOT
try {
    $env:DATA_ROOT = $DataRoot
    $initPy = @'
from config.settings import Settings
from database.session import create_session_factory, init_db
from prompts import seed_builtin_prompts_and_chains

s = Settings()
s.ensure_storage_dirs()
engine = init_db(s.db_path)
SessionLocal = create_session_factory(engine)
with SessionLocal() as db:
    seeded = seed_builtin_prompts_and_chains(db)
engine.dispose()
print("Database initialized:", s.db_path, seeded)
'@
    $initPy | & $venvPython -
    if ($LASTEXITCODE -ne 0) { throw "Database initialization failed." }
} finally {
    Pop-Location
    if ($null -eq $prevDataRoot) {
        Remove-Item Env:DATA_ROOT -ErrorAction SilentlyContinue
    } else {
        $env:DATA_ROOT = $prevDataRoot
    }
}

# 6. Create convenience production launcher (start-studio.cmd) and optional Desktop shortcut
$launcherPath = Join-Path $RepoRoot "start-studio.cmd"
$launchPs1 = Join-Path $RepoRoot "scripts\launch-studio.ps1"
$launcherContent = @"
@echo off
title AI Video Studio
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$launchPs1" -AppRoot "$RepoRoot" -DataRoot "$DataRoot"
if errorlevel 1 (
    echo.
    echo AI Video Studio failed to start. Press any key to close...
    pause >nul
)
"@
Set-Content -Path $launcherPath -Value $launcherContent -Encoding ASCII

if ($CreateDesktopShortcut) {
    $desktopDir = [Environment]::GetFolderPath("Desktop")
    if ($desktopDir -and (Test-Path $desktopDir)) {
        $lnkPath = Join-Path $desktopDir "AI Video Studio.lnk"
        $wsh = New-Object -ComObject WScript.Shell
        $shortcut = $wsh.CreateShortcut($lnkPath)
        $shortcut.TargetPath = "powershell.exe"
        $shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$launchPs1`" -AppRoot `"$RepoRoot`" -DataRoot `"$DataRoot`""
        $shortcut.WorkingDirectory = $DataRoot
        $shortcut.Description = "Launch AI Video Studio (Production Mode)"
        $shortcut.Save()
        Write-Host "Created Desktop shortcut: $lnkPath" -ForegroundColor Green
    }
}

# 7. Run Environment Doctor check
& (Join-Path $PSScriptRoot "doctor.ps1") -RepoRoot $RepoRoot -DataRoot $DataRoot
if ($LASTEXITCODE -ne 0) {
    throw "Post-install Environment Doctor reported failures."
}

Write-Host "AI Video Studio installation complete! Launch via start-studio.cmd or open http://127.0.0.1:8000." -ForegroundColor Green
exit 0
