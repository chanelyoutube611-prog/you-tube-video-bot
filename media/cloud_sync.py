"""Optional, user-controlled cloud archival backup, sync, and recovery subsystem.

Governance & Safety Rules:
- Keep SQLite database and active editing scratch local on D:\\ai-video-studio-data.
- Never assume Google Drive is automatically connected; verify explicit user config.
- Never upload private voice recordings or raw source footage unless the user explicitly
  enables `allow_private_recording_upload` AND approves the sync item.
- Supports SHA-256 duplicate detection, chunked progress tracking, retries, storage
  usage reporting, and verified file restoration.
"""

from __future__ import annotations

import hashlib
import shutil
import time
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from config.settings import Settings
from database.models import CloudSyncRecord
from intelligence.budget import get_or_create_quota_config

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


def get_cloud_storage_status(db: Session, settings: Settings) -> dict[str, Any]:
    """Report verified cloud storage integration status and synced usage metrics."""
    cfg = get_or_create_quota_config(db)
    records = list(db.scalars(select(CloudSyncRecord)).all())

    synced_bytes = sum(r.bytes_total for r in records if r.status == "synced")
    pending_count = sum(1 for r in records if r.status == "pending")
    failed_count = sum(1 for r in records if r.status == "failed")
    synced_count = sum(1 for r in records if r.status == "synced")
    dedup_count = sum(1 for r in records if r.status == "duplicate_skipped")

    drive_desktop_installed = Path(r"C:\Program Files\Google\Drive File Stream").exists()
    target_valid = bool(cfg.cloud_storage_target.strip()) and (
        cfg.cloud_storage_provider != "local_mirror" or Path(cfg.cloud_storage_target).exists()
    )

    return {
        "enabled": cfg.cloud_storage_enabled,
        "provider": cfg.cloud_storage_provider,
        "target": cfg.cloud_storage_target,
        "target_accessible": target_valid,
        "google_drive_desktop_detected": drive_desktop_installed,
        "google_drive_oauth_connected": False,
        "allow_private_recording_upload": cfg.allow_private_recording_upload,
        "reported_subscription_capacity_tb": 5.0,
        "capacity_verification_note": (
            "5 TB Google One / Google Drive capacity is reported by user subscription and not yet "
            "programmatically verified via Google Drive OAuth or Antigravity Google Drive plugin."
        ),
        "metrics": {
            "total_records": len(records),
            "synced_files": synced_count,
            "duplicate_skipped_files": dedup_count,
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
) -> CloudSyncRecord:
    """Validate privacy rules, compute SHA-256, detect duplicates, and queue a backup item."""
    if category not in ALLOWED_SYNC_CATEGORIES:
        raise ValueError(f"Unsupported backup category '{category}'.")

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


def run_pending_sync(
    db: Session,
    *,
    max_retries: int = 2,
) -> list[CloudSyncRecord]:
    """Execute user-approved pending cloud backups with retries and integrity verification."""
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
        for rec in pending:
            rec.status = "failed"
            rec.error_message = (
                "Google Drive OAuth / plugin integration is not connected yet. Connect Google "
                "Drive or mount Google Drive for Desktop and select 'local_mirror' target."
            )
        db.commit()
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
        dest = target_root / rec.category / f"{rec.sha256[:12]}_{src.name}"
        rec.status = "syncing"
        db.commit()

        success = False
        last_err = ""
        for attempt in range(max_retries + 1):
            try:
                if not src.is_file():
                    raise FileNotFoundError(f"Source file missing: {src}")
                transferred = _copy_with_progress(src, dest)
                if _sha256_file(dest) != rec.sha256:
                    raise IOError("Post-upload SHA-256 verification mismatch.")
                rec.remote_path = str(dest)
                rec.bytes_transferred = transferred
                rec.progress_pct = 100
                rec.status = "synced"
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
) -> dict[str, Any]:
    """Restore a previously synced archival file and verify SHA-256 integrity."""
    rec = db.get(CloudSyncRecord, sync_id)
    if rec is None:
        raise FileNotFoundError(f"CloudSyncRecord #{sync_id} not found.")
    if rec.status not in {"synced", "duplicate_skipped"} or not rec.remote_path:
        raise RuntimeError(f"Record #{sync_id} has no verified remote backup to restore.")

    remote_file = Path(rec.remote_path)
    if not remote_file.is_file():
        raise FileNotFoundError(f"Remote backup artifact missing: {remote_file}")

    dest = Path(destination_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(remote_file, dest)
    restored_hash = _sha256_file(dest)
    if restored_hash != rec.sha256:
        raise IOError("Restored file SHA-256 mismatch.")

    return {
        "sync_id": rec.id,
        "restored_to": str(dest.resolve()),
        "bytes_restored": dest.stat().st_size,
        "sha256_verified": True,
    }
