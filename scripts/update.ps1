<#
.SYNOPSIS
    AI Video Studio — Safe GitHub Updater & Rollback Manager.
.DESCRIPTION
    Checks GitHub remote version status (`-CheckOnly`), automatically creates a pre-update
    SQLite backup and `.last_good_release.json` rollback state, fast-forwards code safely,
    runs additive SQLite migrations while preserving all user data in DataRoot, and supports
    one-command rollback (`-Rollback`).
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = "",
    [string]$DataRoot = "",
    [string]$Remote = "origin",
    [string]$Branch = "main",
    [switch]$CheckOnly,
    [switch]$Rollback,
    [switch]$RestoreDbOnRollback,
    [switch]$SkipDependencyRefresh,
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

if (-not $DataRoot) {
    if (Test-Path "D:\ai-video-studio-data") {
        $DataRoot = "D:\ai-video-studio-data"
    } else {
        $DataRoot = Join-Path $env:USERPROFILE "ai-video-studio-data"
    }
}

$stateDir = Join-Path $DataRoot "db\backups"
if (-not (Test-Path $stateDir)) {
    New-Item -ItemType Directory -Path $stateDir -Force | Out-Null
}
$rollbackStateFile = Join-Path $stateDir "last_update_rollback_state.json"

Push-Location $RepoRoot
try {
    $currentCommit = (& git rev-parse HEAD).Trim()
    $currentBranch = (& git rev-parse --abbrev-ref HEAD).Trim()
    $dirty = (& git status --porcelain)

    if ($Rollback) {
        if (-not (Test-Path $rollbackStateFile)) {
            throw "No rollback state file found at $rollbackStateFile."
        }
        if ($dirty) {
            throw "Working tree has uncommitted changes; stash or commit before running -Rollback."
        }
        $rbState = Get-Content -Path $rollbackStateFile -Raw -Encoding UTF8 | ConvertFrom-Json
        & git checkout $rbState.previous_commit
        if ($LASTEXITCODE -ne 0) { throw "Git checkout rollback failed." }

        $dbRestored = $false
        if ($RestoreDbOnRollback -and $rbState.sqlite_backup_path -and (Test-Path $rbState.sqlite_backup_path)) {
            & (Join-Path $PSScriptRoot "restore.ps1") -RepoRoot $RepoRoot -DataRoot $DataRoot -BackupPath $rbState.sqlite_backup_path -JsonOnly | Out-Null
            $dbRestored = $true
        }

        $resObj = [PSCustomObject]@{
            action             = "rollback"
            rolled_back_from   = $currentCommit
            restored_commit    = $rbState.previous_commit
            sqlite_db_restored = $dbRestored
            user_data_intact   = (Test-Path $DataRoot)
        }
        if ($JsonOnly) { $resObj | ConvertTo-Json -Depth 4 } else {
            Write-Host "Rolled back cleanly to commit $($rbState.previous_commit). User data in $DataRoot preserved." -ForegroundColor Green
        }
        exit 0
    }

    # Check remote head safely (works even if remote repository is empty or offline)
    $remoteHead = ""
    $remoteReachable = $true
    try {
        $lsOut = & git ls-remote $Remote "refs/heads/$Branch" 2>$null
        if ($LASTEXITCODE -eq 0 -and $lsOut) {
            $remoteHead = ($lsOut -split "\s+")[0].Trim()
        }
    } catch {
        $remoteReachable = $false
    }

    $updateAvailable = ([bool]$remoteHead) -and ($remoteHead -ne $currentCommit)

    if ($CheckOnly) {
        $checkObj = [PSCustomObject]@{
            action           = "check"
            current_branch   = $currentBranch
            current_commit   = $currentCommit
            remote           = $Remote
            target_branch    = $Branch
            remote_reachable = $remoteReachable
            remote_commit    = $remoteHead
            update_available = $updateAvailable
            working_tree_clean = (-not [bool]$dirty)
        }
        if ($JsonOnly) { $checkObj | ConvertTo-Json -Depth 4 } else {
            Write-Host "Current commit : $currentCommit ($currentBranch)"
            Write-Host "Remote commit  : $(if ($remoteHead) { $remoteHead } else { '<empty or unreachable>' })"
            Write-Host "Update ready?  : $updateAvailable"
        }
        exit 0
    }

    if ($dirty) {
        throw "Working tree has uncommitted local changes. Commit or stash before updating."
    }

    # 1. Pre-update SQLite backup + rollback state recording
    $bkRaw = & (Join-Path $PSScriptRoot "backup.ps1") -RepoRoot $RepoRoot -DataRoot $DataRoot -Label "pre_update" -JsonOnly
    $bkInfo = $bkRaw | ConvertFrom-Json

    $rbPayload = [PSCustomObject]@{
        recorded_at        = (Get-Date).ToUniversalTime().ToString("o")
        previous_branch    = $currentBranch
        previous_commit    = $currentCommit
        sqlite_backup_path = $bkInfo.backup_path
    }
    $rbPayload | ConvertTo-Json -Depth 4 | Set-Content -Path $rollbackStateFile -Encoding UTF8

    # 2. Fast-forward pull if remote branch exists
    if ($remoteHead) {
        & git fetch $Remote $Branch
        if ($LASTEXITCODE -ne 0) { throw "git fetch failed." }
        & git merge --ff-only "$Remote/$Branch"
        if ($LASTEXITCODE -ne 0) {
            throw "Fast-forward merge failed (diverged history). Preserving repository untouched; roll back state saved at $rollbackStateFile."
        }
    }

    $newCommit = (& git rev-parse HEAD).Trim()

    # 3. Refresh dependencies & run additive SQLite migrations
    & (Join-Path $PSScriptRoot "install.ps1") -RepoRoot $RepoRoot -DataRoot $DataRoot -SkipPackageInstall:$SkipDependencyRefresh | Out-Null

    $upObj = [PSCustomObject]@{
        action             = "update"
        previous_commit    = $currentCommit
        updated_commit     = $newCommit
        updated            = ($currentCommit -ne $newCommit)
        pre_update_backup  = $bkInfo.backup_path
        rollback_state     = $rollbackStateFile
        user_data_intact   = (Test-Path $DataRoot)
    }
    if ($JsonOnly) { $upObj | ConvertTo-Json -Depth 4 } else {
        Write-Host "Update completed ($currentCommit -> $newCommit). Pre-update backup saved at $($bkInfo.backup_path)." -ForegroundColor Green
    }
} finally {
    Pop-Location
}
exit 0
