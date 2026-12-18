"""Atomic online SQLite backup and verified restore utilities."""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def create_sqlite_backup(db_path: Path | str, backup_dir: Path | str) -> dict[str, Any]:
    """Perform a WAL-safe online backup of the SQLite database using sqlite3.backup."""
    src_path = Path(db_path)
    if not src_path.is_file():
        raise FileNotFoundError(f"SQLite database file not found: {src_path}")

    out_dir = Path(backup_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = out_dir / f"ai_video_studio_backup_{stamp}.db"

    with sqlite3.connect(str(src_path)) as src_conn, sqlite3.connect(str(backup_path)) as dst_conn:
        src_conn.backup(dst_conn)

    # Verify backup integrity immediately
    with sqlite3.connect(str(backup_path)) as check_conn:
        integrity = check_conn.execute("PRAGMA integrity_check;").fetchone()
        if not integrity or integrity[0] != "ok":
            raise RuntimeError(f"Backup integrity check failed: {integrity}")

    return {
        "backup_path": str(backup_path.resolve()),
        "size_bytes": backup_path.stat().st_size,
        "sha256": _sha256(backup_path),
        "integrity_check": "ok",
        "created_at": stamp,
    }


def list_sqlite_backups(backup_dir: Path | str) -> list[dict[str, Any]]:
    """List available local SQLite backups newest-first."""
    out_dir = Path(backup_dir)
    if not out_dir.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for f in sorted(out_dir.glob("ai_video_studio_backup_*.db"), reverse=True):
        items.append(
            {
                "file_name": f.name,
                "backup_path": str(f.resolve()),
                "size_bytes": f.stat().st_size,
                "modified_at": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(),
            }
        )
    return items


def restore_sqlite_backup(backup_path: Path | str, target_db_path: Path | str) -> dict[str, Any]:
    """Validate backup integrity first, then atomically restore into target_db_path."""
    b_path = Path(backup_path)
    if not b_path.is_file():
        raise FileNotFoundError(f"Backup file not found: {b_path}")

    with sqlite3.connect(str(b_path)) as check_conn:
        integrity = check_conn.execute("PRAGMA integrity_check;").fetchone()
        if not integrity or integrity[0] != "ok":
            raise RuntimeError(f"Refusing to restore corrupt backup: {integrity}")

    t_path = Path(target_db_path)
    t_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(b_path)) as src_conn, sqlite3.connect(str(t_path)) as dst_conn:
        src_conn.backup(dst_conn)

    return {
        "restored_from": str(b_path.resolve()),
        "restored_to": str(t_path.resolve()),
        "size_bytes": t_path.stat().st_size,
        "sha256": _sha256(t_path),
        "integrity_check": "ok",
    }
