"""Optional, user-controlled cloud archival backup, sync, and recovery subsystem.

Governance & Safety Rules:
- Keep SQLite database and active editing scratch local on D:\\ai-video-studio-data.
- Never assume Google Drive is automatically connected; verify explicit user config.
- Never upload private voice recordings or raw source footage unless the user explicitly
  enables `allow_private_recording_upload` AND approves the sync item.
- Supports both `local_mirror` and OAuth-authorized `google_drive` (resumable chunked
  uploads, conflict resolution policies, retries, SHA-256 dedup, and verified restore).
"""

from __future__ import annotations

import hashlib
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from config.oauth import ensure_valid_access_token, get_oauth_status
from config.settings import Settings, get_settings
from database.models import CloudSyncRecord
from intelligence.budget import get_or_create_quota_config
from media.google_drive import ALLOWED_CONFLICT_POLICIES, GoogleDriveClient

ALLOWED_SYNC_CATEGORIES = frozenset(
    {
        "original_media",
        "research_assets",
        "generated_videos",
        "thumbnails",
        "project_backups",
        "publishing_packages",
    }
)


def _sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            buf = fh.read(chunk_size)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def _is_private_source_path(file_path: Path, settings: Settings) -> bool:
    resolved = file_path.resolve()
    for protected in (settings.recordings_dir, settings.media_sources_dir):
        try:
            resolved.relative_to(protected.resolve())
            return True
        except ValueError:
            continue
    return False


def get_cloud_storage_status(
    db: Session,
    settings: Settings,
    *,
    drive_transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Report verified cloud storage integration status, OAuth state, and synced usage metrics."""
    cfg = get_or_create_quota_config(db)
    records = list(db.scalars(select(CloudSyncRecord)).all())

    synced_bytes = sum(r.bytes_total for r in records if r.status == "synced")
    pending_count = sum(1 for r in records if r.status == "pending")
    failed_count = sum(1 for r in records if r.status == "failed")
    synced_count = sum(1 for r in records if r.status == "synced")
    dedup_count = sum(1 for r in records if r.status == "duplicate_skipped")
    conflict_count = sum(1 for r in records if r.status == "conflict_skipped")

    drive_desktop_installed = Path(r"C:\Program Files\Google\Drive File Stream").exists()
    drive_oauth = get_oauth_status(settings.data_root, "google_drive")
    oauth_connected = bool(drive_oauth["authorized"])

    verified_quota: dict[str, Any] | None = None
    if oauth_connected and cfg.cloud_storage_provider == "google_drive":
        try:
            tok = ensure_valid_access_token(settings.data_root, "google_drive", transport=drive_transport)
            verified_quota = GoogleDriveClient(tok, transport=drive_transport).get_storage_quota()
        except Exception:
            verified_quota = None

    if cfg.cloud_storage_provider == "google_drive":
        target_valid = oauth_connected
    else:
        target_valid = bool(cfg.cloud_storage_target.strip()) and (
            cfg.cloud_storage_provider != "local_mirror" or Path(cfg.cloud_storage_target).exists()
        )

    return {
        "enabled": cfg.cloud_storage_enabled,
        "provider": cfg.cloud_storage_provider,
        "target": cfg.cloud_storage_target,
        "target_accessible": target_valid,
        "google_drive_desktop_detected": drive_desktop_installed,
        "google_drive_oauth_connected": oauth_connected,
        "google_drive_oauth": drive_oauth,
        "verified_drive_quota": verified_quota,
        "allow_private_recording_upload": cfg.allow_private_recording_upload,
        "reported_subscription_capacity_tb": 5.0,
        "capacity_verification_note": (
            f"Verified via Google Drive OAuth ({verified_quota['limit_tb']} TB quota)."
            if verified_quota and verified_quota.get("limit_tb")
            else (
                "5 TB Google One / Google Drive capacity is reported by user subscription and not yet "
                "programmatically verified until Google Drive OAuth is authorized."
            )
        ),
        "metrics": {
            "total_records": len(records),
            "synced_files": synced_count,
            "duplicate_skipped_files": dedup_count,
            "conflict_skipped_files": conflict_count,
            "pending_files": pending_count,
            "failed_files": failed_count,
            "synced_bytes": synced_bytes,
            "synced_mb": round(synced_bytes / (1024 * 1024), 3),
        },
    }


def queue_backup_item(
    db: Session,
    settings: Settings,
    *,
    local_path: Path | str,
    category: str,
    project_id: int | None = None,
    user_approved: bool = False,
    conflict_policy: str = "keep_both",
) -> CloudSyncRecord:
    """Validate privacy rules, compute SHA-256, detect duplicates, and queue a backup item."""
    if category not in ALLOWED_SYNC_CATEGORIES:
        raise ValueError(f"Unsupported backup category '{category}'.")
    if conflict_policy not in ALLOWED_CONFLICT_POLICIES:
        raise ValueError(f"Unsupported conflict_policy '{conflict_policy}'.")

    src = Path(local_path)
    if not src.is_file():
        raise FileNotFoundError(f"Backup source file does not exist: {src}")

    cfg = get_or_create_quota_config(db)
    if not user_approved:
        raise PermissionError("User approval is required before queuing any file for cloud backup.")

    is_private = category == "original_media" or _is_private_source_path(src, settings)
    if is_private and not cfg.allow_private_recording_upload:
        raise PermissionError(
            "Private recordings and original source media are blocked from upload until "
            "`allow_private_recording_upload` is explicitly enabled in Resource Control settings."
        )

    digest = _sha256_file(src)
    size_bytes = src.stat().st_size

    existing_synced = db.scalar(
        select(CloudSyncRecord)
        .where(
            CloudSyncRecord.sha256 == digest,
            CloudSyncRecord.status == "synced",
        )
        .order_by(CloudSyncRecord.id.desc())
    )

    if existing_synced is not None:
        rec = CloudSyncRecord(
            project_id=project_id,
            category=category,
            local_path=str(src.resolve()),
            remote_path=existing_synced.remote_path,
            remote_file_id=existing_synced.remote_file_id,
            conflict_policy=conflict_policy,
            conflict_resolution="duplicate_sha256",
            sha256=digest,
            bytes_total=size_bytes,
            bytes_transferred=size_bytes,
            progress_pct=100,
            retry_count=0,
            status="duplicate_skipped",
            user_approved=True,
            error_message="",
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    rec = CloudSyncRecord(
        project_id=project_id,
        category=category,
        local_path=str(src.resolve()),
        remote_path="",
        remote_file_id="",
        conflict_policy=conflict_policy,
        conflict_resolution="none",
        sha256=digest,
        bytes_total=size_bytes,
        bytes_transferred=0,
        progress_pct=0,
        retry_count=0,
        status="pending",
        user_approved=True,
        error_message="",
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def _copy_with_progress(src: Path, dst: Path, chunk_size: int = 256 * 1024) -> int:
    dst.parent.mkdir(parents=True, exist_ok=True)
    transferred = 0
    with src.open("rb") as fin, dst.open("wb") as fout:
        while True:
            chunk = fin.read(chunk_size)
            if not chunk:
                break
            fout.write(chunk)
            transferred += len(chunk)
    return transferred


def _resolve_local_mirror_dest(
    src: Path,
    category_dir: Path,
    sha256: str,
    conflict_policy: str,
) -> tuple[str, Path, str]:
    """Apply conflict policy (`skip`, `keep_both`, `overwrite_remote`, `prefer_newer`) on local mirror."""
    base_dest = category_dir / src.name
    if not base_dest.exists():
        return "write", base_dest, "no_conflict"

    existing_sha = _sha256_file(base_dest)
    if existing_sha == sha256:
        return "duplicate_skip", base_dest, "identical_sha256_on_mirror"

    if conflict_policy == "skip":
        return "conflict_skip", base_dest, "conflict_skipped_existing_mirror"
    if conflict_policy == "overwrite_remote":
        return "write", base_dest, "overwrote_existing_mirror"
    if conflict_policy == "prefer_newer":
        if base_dest.stat().st_mtime >= src.stat().st_mtime:
            return "conflict_skip", base_dest, "mirror_is_newer_kept_mirror"
        return "write", base_dest, "local_is_newer_overwrote_mirror"

    stamped = category_dir / f"{sha256[:12]}_{src.name}"
    return "write", stamped, f"kept_both_renamed_to_{stamped.name}"


def run_pending_sync(
    db: Session,
    *,
    settings: Settings | None = None,
    max_retries: int = 2,
    drive_transport: httpx.BaseTransport | None = None,
) -> list[CloudSyncRecord]:
    """Execute user-approved pending cloud backups across `local_mirror` or OAuth `google_drive`."""
    active_settings = settings or get_settings()
    cfg = get_or_create_quota_config(db)
    pending = list(
        db.scalars(
            select(CloudSyncRecord)
            .where(
                CloudSyncRecord.status.in_(["pending", "failed"]),
                CloudSyncRecord.user_approved.is_(True),
            )
            .order_by(CloudSyncRecord.id.asc())
        ).all()
    )

    if not pending:
        return []

    if not cfg.cloud_storage_enabled or cfg.cloud_storage_provider == "none":
        for rec in pending:
            rec.status = "failed"
            rec.error_message = (
                "Cloud storage synchronization is disabled. Enable it and choose an approved "
                "provider ('local_mirror' or connected 'google_drive') in Resource Control."
            )
        db.commit()
        return pending

    if cfg.cloud_storage_provider == "google_drive":
        oauth = get_oauth_status(active_settings.data_root, "google_drive")
        if not oauth["authorized"]:
            for rec in pending:
                rec.status = "failed"
                rec.error_message = (
                    "Google Drive OAuth is not authorized yet. Place Desktop OAuth client JSON at "
                    f"{oauth['expected_client_secret_path']} and complete OAuth sign-in, or use 'local_mirror'."
                )
            db.commit()
            return pending

        token = ensure_valid_access_token(
            active_settings.data_root, "google_drive", transport=drive_transport
        )
        client = GoogleDriveClient(token, transport=drive_transport)
        root_folder_name = cfg.cloud_storage_target.strip() or "AI_Video_Studio_Backups"
        root_id = client.ensure_folder(root_folder_name)

        for rec in pending:
            src = Path(rec.local_path)
            rec.status = "syncing"
            db.commit()
            try:
                if not src.is_file():
                    raise FileNotFoundError(f"Source file missing: {src}")
                cat_folder_id = client.ensure_folder(rec.category, parent_id=root_id)

                def _on_progress(done: int, total: int) -> None:
                    rec.bytes_transferred = done
                    rec.progress_pct = int(round((done / max(1, total)) * 100))

                result = client.resumable_upload(
                    src,
                    local_sha256=rec.sha256,
                    folder_id=cat_folder_id,
                    conflict_policy=rec.conflict_policy or "keep_both",
                    max_retries=max_retries,
                    progress_cb=_on_progress,
                )
                rec.remote_file_id = result["file_id"]
                rec.remote_path = f"gdrive://{root_folder_name}/{rec.category}/{result['remote_name']}"
                rec.bytes_transferred = result["bytes_transferred"]
                rec.progress_pct = 100 if result["status"] in {"synced", "duplicate_skipped"} else 0
                rec.status = result["status"]
                rec.conflict_resolution = result["conflict_resolution"]
                rec.error_message = ""
            except Exception as exc:
                rec.retry_count += 1
                rec.status = "failed"
                rec.error_message = str(exc)
            db.commit()
            db.refresh(rec)
        return pending

    if cfg.cloud_storage_provider != "local_mirror":
        for rec in pending:
            rec.status = "failed"
            rec.error_message = f"Unsupported cloud storage provider: {cfg.cloud_storage_provider}"
        db.commit()
        return pending

    target_root = Path(cfg.cloud_storage_target.strip())
    if not cfg.cloud_storage_target.strip():
        for rec in pending:
            rec.status = "failed"
            rec.error_message = "cloud_storage_target directory is empty."
        db.commit()
        return pending

    for rec in pending:
        src = Path(rec.local_path)
        rec.status = "syncing"
        db.commit()

        success = False
        last_err = ""
        for attempt in range(max_retries + 1):
            try:
                if not src.is_file():
                    raise FileNotFoundError(f"Source file missing: {src}")
                action, dest, resolution = _resolve_local_mirror_dest(
                    src,
                    target_root / rec.category,
                    rec.sha256,
                    rec.conflict_policy or "keep_both",
                )
                if action == "duplicate_skip":
                    rec.remote_path = str(dest)
                    rec.bytes_transferred = rec.bytes_total
                    rec.progress_pct = 100
                    rec.status = "duplicate_skipped"
                    rec.conflict_resolution = resolution
                    rec.error_message = ""
                    success = True
                    break
                if action == "conflict_skip":
                    rec.remote_path = str(dest)
                    rec.bytes_transferred = 0
                    rec.progress_pct = 0
                    rec.status = "conflict_skipped"
                    rec.conflict_resolution = resolution
                    rec.error_message = ""
                    success = True
                    break

                transferred = _copy_with_progress(src, dest)
                if _sha256_file(dest) != rec.sha256:
                    raise IOError("Post-upload SHA-256 verification mismatch.")
                rec.remote_path = str(dest)
                rec.bytes_transferred = transferred
                rec.progress_pct = 100
                rec.status = "synced"
                rec.conflict_resolution = resolution
                rec.error_message = ""
                success = True
                break
            except Exception as exc:
                last_err = str(exc)
                rec.retry_count += 1
                if attempt < max_retries:
                    time.sleep(0.05)

        if not success:
            rec.status = "failed"
            rec.error_message = last_err
        db.commit()
        db.refresh(rec)

    return pending


def restore_synced_item(
    db: Session,
    *,
    sync_id: int,
    destination_path: Path | str,
    settings: Settings | None = None,
    drive_transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Restore a previously synced archival file (from Google Drive or local mirror) and verify SHA-256."""
    rec = db.get(CloudSyncRecord, sync_id)
    if rec is None:
        raise FileNotFoundError(f"CloudSyncRecord #{sync_id} not found.")
    if rec.status not in {"synced", "duplicate_skipped"} or (not rec.remote_path and not rec.remote_file_id):
        raise RuntimeError(f"Record #{sync_id} has no verified remote backup to restore.")

    dest = Path(destination_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if rec.remote_path.startswith("gdrive://") and rec.remote_file_id:
        active_settings = settings or get_settings()
        token = ensure_valid_access_token(
            active_settings.data_root, "google_drive", transport=drive_transport
        )
        client = GoogleDriveClient(token, transport=drive_transport)
        client.download_file(rec.remote_file_id, dest)
    else:
        remote_file = Path(rec.remote_path)
        if not remote_file.is_file():
            raise FileNotFoundError(f"Remote backup artifact missing: {remote_file}")
        shutil.copy2(remote_file, dest)

    restored_hash = _sha256_file(dest)
    if restored_hash != rec.sha256:
        dest.unlink(missing_ok=True)
        raise IOError("Restored file SHA-256 mismatch.")

    return {
        "sync_id": rec.id,
        "restored_to": str(dest.resolve()),
        "bytes_restored": dest.stat().st_size,
        "sha256_verified": True,
        "restored_at": datetime.now(timezone.utc).isoformat(),
    }
