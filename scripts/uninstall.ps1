<#
.SYNOPSIS
    AI Video Studio — Safe Uninstaller with User-Data Preservation by Default.
.DESCRIPTION
    Removes local build artifacts (.venv, frontend/node_modules, frontend/dist,
    start-studio.cmd, and Desktop shortcut) while strictly PRESERVING all private user
    media, voice recordings, renders, OAuth tokens, and SQLite databases in DataRoot
    unless `-PurgeUserData -ConfirmPurge "DELETE-ALL-USER-DATA"` is explicitly supplied.
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = "",
    [string]$DataRoot = "",
    [switch]$PurgeUserData,
    [string]$ConfirmPurge = "",
    [switch]$DryRun,
    [switch]$JsonOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $RepoRoot) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
} else {
    $RepoRoot = (Resolve-Path $RepoRoot).Path
}

if (-not $DataRoot) {
    if (Test-Path "D:\ai-video-studio-data") {
        $DataRoot = "D:\ai-video-studio-data"
    } else {
        $DataRoot = Join-Path $env:USERPROFILE "ai-video-studio-data"
    }
}

$desktopDir = [Environment]::GetFolderPath("Desktop")
$shortcutPath = if ($desktopDir) { Join-Path $desktopDir "AI Video Studio.lnk" } else { "" }

$runtimeTargets = @(
    (Join-Path $RepoRoot ".venv"),
    (Join-Path $RepoRoot "frontend\node_modules"),
    (Join-Path $RepoRoot "frontend\dist"),
    (Join-Path $RepoRoot "start-studio.cmd")
)
if ($shortcutPath) {
    $runtimeTargets += $shortcutPath
}

$willPurgeData = $false
if ($PurgeUserData) {
    if ($ConfirmPurge -ne "DELETE-ALL-USER-DATA") {
        throw "Refusing to delete private DataRoot ($DataRoot) without -ConfirmPurge 'DELETE-ALL-USER-DATA'."
    }
    $willPurgeData = $true
}

$removed = @()
foreach ($t in $runtimeTargets) {
    if (Test-Path $t) {
        if (-not $DryRun) {
            Remove-Item -Path $t -Recurse -Force
        }
        $removed += $t
    }
}

if ($willPurgeData -and (Test-Path $DataRoot)) {
    if (-not $DryRun) {
        Remove-Item -Path $DataRoot -Recurse -Force
    }
    $removed += $DataRoot
}

$result = [PSCustomObject]@{
    dry_run            = [bool]$DryRun
    removed_targets    = $removed
    user_data_root     = $DataRoot
    user_data_preserved = (-not $willPurgeData)
}

if ($JsonOnly) {
    $result | ConvertTo-Json -Depth 4
} else {
    Write-Host "=== AI Video Studio Uninstaller ===" -ForegroundColor Cyan
    Write-Host "DryRun             : $([bool]$DryRun)"
    Write-Host "User Data Preserved: $(-not $willPurgeData) ($DataRoot)" -ForegroundColor Green
    foreach ($r in $removed) {
        Write-Host "  Removed: $r"
    }
}
exit 0
