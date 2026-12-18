<#
.SYNOPSIS
    AI Video Studio — Reproducible Windows Setup.exe Builder (Inno Setup 6).
.DESCRIPTION
    Builds the Vite production frontend bundle, stages a clean zero-secret/zero-media
    application tree, compiles installer\AI-Video-Studio.iss into
    dist-installer\AI-Video-Studio-Setup.exe, and writes SHA256SUMS.txt.
#>
[CmdletBinding()]
param(
    [string]$Version = "1.1.0",
    [string]$OutputDir = "",
    [switch]$SkipFrontendBuild,
    [switch]$JsonOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if (-not $OutputDir) {
    $OutputDir = Join-Path $RepoRoot "dist-installer"
}
$StageDir = Join-Path $OutputDir "stage"

# 1. Locate Inno Setup 6 compiler (ISCC.exe)
$isccCandidates = @(
    (Get-Command "iscc" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue),
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
) | Where-Object { $_ -and (Test-Path $_) }

$iscc = $isccCandidates | Select-Object -First 1
if (-not $iscc) {
    throw "Inno Setup 6 (ISCC.exe) not found. Install via: winget install --id JRSoftware.InnoSetup -e"
}

# 2. Build frontend production assets (frontend/dist)
$frontendDir = Join-Path $RepoRoot "frontend"
if (-not $SkipFrontendBuild) {
    if (-not (Test-Path (Join-Path $frontendDir "node_modules"))) {
        Push-Location $frontendDir
        try { & npm.cmd install; if ($LASTEXITCODE -ne 0) { throw "npm.cmd install failed." } } finally { Pop-Location }
    }
    Push-Location $frontendDir
    try {
        if ($JsonOnly) {
            & npm.cmd run build | Out-Null
        } else {
            & npm.cmd run build
        }
        if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed." }
    } finally {
        Pop-Location
    }
}
if (-not (Test-Path (Join-Path $frontendDir "dist\index.html"))) {
    throw "Missing frontend/dist/index.html. Run npm.cmd run build in frontend/ first."
}

# 3. Assemble clean staging tree (strictly excludes secrets, .venv, node_modules, media, DBs)
if (Test-Path $StageDir) {
    Remove-Item -Path $StageDir -Recurse -Force
}
New-Item -ItemType Directory -Path $StageDir -Force | Out-Null

$excludeTop = @(
    ".git",
    ".venv",
    ".pytest_cache",
    ".ruff_cache",
    ".env",
    "start-studio.cmd",
    "dist-installer",
    "build",
    "dist"
)
Get-ChildItem -Path $RepoRoot -Force | Where-Object { $excludeTop -notcontains $_.Name } | ForEach-Object {
    Copy-Item -Path $_.FullName -Destination $StageDir -Recurse -Force
}

$stageNodeModules = Join-Path $StageDir "frontend\node_modules"
if (Test-Path $stageNodeModules) {
    Remove-Item -Path $stageNodeModules -Recurse -Force
}
$stagePycaches = Get-ChildItem -Path $StageDir -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue
foreach ($pc in $stagePycaches) {
    Remove-Item -Path $pc.FullName -Recurse -Force -ErrorAction SilentlyContinue
}

# Safety check: ensure zero secrets or media leaked into installer stage
$forbidden = Get-ChildItem -Path $StageDir -Recurse -File -ErrorAction SilentlyContinue | Where-Object {
    $_.Extension -in @(".db", ".sqlite", ".sqlite3", ".mp4", ".wav", ".mp3", ".onnx", ".bin") -or
    $_.Name -eq ".env" -or
    $_.Name -like "*client_secret*.json" -or
    $_.Name -like "*token*.json"
}
if ($forbidden) {
    $paths = ($forbidden | ForEach-Object { $_.FullName }) -join ", "
    throw "Refusing to package forbidden files in installer stage: $paths"
}

# 4. Compile AI-Video-Studio-Setup.exe via Inno Setup 6
$issPath = Join-Path $RepoRoot "installer\AI-Video-Studio.iss"
& $iscc "/Q" "/DAppVersion=$Version" "/DStageDir=$StageDir" "/DOutputDir=$OutputDir" $issPath
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup compilation failed with exit code $LASTEXITCODE."
}

$setupExe = Join-Path $OutputDir "AI-Video-Studio-Setup.exe"
if (-not (Test-Path $setupExe)) {
    throw "Expected installer binary not created: $setupExe"
}

$sha = (Get-FileHash -Path $setupExe -Algorithm SHA256).Hash.ToLower()
$sumsPath = Join-Path $OutputDir "SHA256SUMS.txt"
"$sha  AI-Video-Studio-Setup.exe" | Set-Content -Path $sumsPath -Encoding UTF8

# Clean up staging directory after compiling Setup.exe
Remove-Item -Path $StageDir -Recurse -Force -ErrorAction SilentlyContinue

$result = [PSCustomObject]@{
    installer_path = (Resolve-Path $setupExe).Path
    size_bytes     = (Get-Item $setupExe).Length
    sha256         = $sha
    sums_path      = (Resolve-Path $sumsPath).Path
    version        = $Version
}

if ($JsonOnly) {
    $result | ConvertTo-Json -Depth 4
} else {
    Write-Host "Built Windows Installer:" -ForegroundColor Green
    Write-Host "  Executable : $($result.installer_path) ($($result.size_bytes) bytes)"
    Write-Host "  SHA-256    : $($result.sha256)"
}
exit 0
