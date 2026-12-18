"""Google Drive REST API v3 client: folder management, conflict inspection,
resumable chunked uploads (`uploadType=resumable` with HTTP 308 range recovery),
retry backoff, and streaming download/restore.
"""

from __future__ import annotations

import json
import mimetypes
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
DRIVE_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
DRIVE_ABOUT_URL = "https://www.googleapis.com/drive/v3/about"

# Google Drive requires resumable upload chunks to be multiples of 256 KiB.
RESUMABLE_CHUNK_BYTES = 256 * 1024
ALLOWED_CONFLICT_POLICIES = frozenset({"skip", "keep_both", "overwrite_remote", "prefer_newer"})


class GoogleDriveClient:
    """Thin, deterministic Google Drive v3 client built on `httpx`."""

    def __init__(
        self,
        access_token: str,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 30.0,
    ) -> None:
        if not access_token.strip():
            raise ValueError("GoogleDriveClient requires a non-empty OAuth access token.")
        self._token = access_token.strip()
        self._transport = transport
        self._timeout = timeout

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        base = {"Authorization": f"Bearer {self._token}"}
        if extra:
            base.update(extra)
        return base

    def get_storage_quota(self) -> dict[str, Any]:
        """Fetch verified Drive storage quota from `about?fields=storageQuota,user`."""
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            resp = client.get(
                DRIVE_ABOUT_URL,
                params={"fields": "storageQuota,user(displayName)"},
                headers=self._headers(),
            )
            resp.raise_for_status()
            data = resp.json()
        quota = data.get("storageQuota") or {}
        limit_b = int(quota.get("limit") or 0)
        usage_b = int(quota.get("usage") or 0)
        return {
            "limit_bytes": limit_b,
            "usage_bytes": usage_b,
            "limit_tb": round(limit_b / (1024**4), 3) if limit_b else None,
            "usage_gb": round(usage_b / (1024**3), 3),
            "user_display_name": str((data.get("user") or {}).get("displayName") or ""),
        }

    def ensure_folder(self, folder_name: str, parent_id: str = "root") -> str:
        """Find or create a Drive folder under `parent_id` and return its `fileId`."""
        safe_name = folder_name.replace("'", "\\'")
        q = (
            f"name = '{safe_name}' and '{parent_id}' in parents "
            "and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
        )
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            resp = client.get(
                DRIVE_FILES_URL,
                params={"q": q, "fields": "files(id,name)", "pageSize": 1},
                headers=self._headers(),
            )
            resp.raise_for_status()
            files = resp.json().get("files") or []
            if files:
                return str(files[0]["id"])

            create_resp = client.post(
                DRIVE_FILES_URL,
                headers=self._headers({"Content-Type": "application/json"}),
                content=json.dumps(
                    {
                        "name": folder_name,
                        "mimeType": "application/vnd.google-apps.folder",
                        "parents": [parent_id],
                    }
                ).encode("utf-8"),
            )
            create_resp.raise_for_status()
            return str(create_resp.json()["id"])

    def find_file_in_folder(self, filename: str, folder_id: str) -> dict[str, Any] | None:
        """Look up an existing active file in `folder_id` for conflict handling."""
        safe_name = filename.replace("'", "\\'")
        q = f"name = '{safe_name}' and '{folder_id}' in parents and trashed = false"
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            resp = client.get(
                DRIVE_FILES_URL,
                params={
                    "q": q,
                    "fields": "files(id,name,size,modifiedTime,appProperties)",
                    "pageSize": 5,
                },
                headers=self._headers(),
            )
            resp.raise_for_status()
            files = resp.json().get("files") or []
            return files[0] if files else None

    def resolve_upload_plan(
        self,
        *,
        local_file: Path,
        local_sha256: str,
        folder_id: str,
        conflict_policy: str = "keep_both",
    ) -> dict[str, Any]:
        """Determine whether to upload new, overwrite existing, rename (`keep_both`), or skip."""
        if conflict_policy not in ALLOWED_CONFLICT_POLICIES:
            raise ValueError(f"Unsupported conflict_policy '{conflict_policy}'.")

        remote = self.find_file_in_folder(local_file.name, folder_id)
        if remote is None:
            return {
                "action": "create",
                "remote_name": local_file.name,
                "existing_file_id": "",
                "resolution": "no_conflict",
            }

        remote_sha = str((remote.get("appProperties") or {}).get("sha256") or "")
        if remote_sha and remote_sha == local_sha256:
            return {
                "action": "duplicate_skip",
                "remote_name": str(remote["name"]),
                "existing_file_id": str(remote["id"]),
                "resolution": "identical_sha256_on_remote",
            }

        if conflict_policy == "skip":
            return {
                "action": "conflict_skip",
                "remote_name": str(remote["name"]),
                "existing_file_id": str(remote["id"]),
                "resolution": "conflict_skipped_existing_remote",
            }

        if conflict_policy == "overwrite_remote":
            return {
                "action": "update",
                "remote_name": local_file.name,
                "existing_file_id": str(remote["id"]),
                "resolution": "overwrote_existing_remote",
            }

        if conflict_policy == "prefer_newer":
            remote_mtime_raw = str(remote.get("modifiedTime") or "")
            local_mtime = datetime.fromtimestamp(local_file.stat().st_mtime, tz=timezone.utc)
            if remote_mtime_raw:
                remote_dt = datetime.fromisoformat(remote_mtime_raw.replace("Z", "+00:00"))
                if remote_dt >= local_mtime:
                    return {
                        "action": "conflict_skip",
                        "remote_name": str(remote["name"]),
                        "existing_file_id": str(remote["id"]),
                        "resolution": "remote_is_newer_kept_remote",
                    }
            return {
                "action": "update",
                "remote_name": local_file.name,
                "existing_file_id": str(remote["id"]),
                "resolution": "local_is_newer_overwrote_remote",
            }

        # Default: keep_both
        stem = local_file.stem
        suffix = local_file.suffix
        stamped = f"{stem}_{local_sha256[:10]}{suffix}"
        return {
            "action": "create",
            "remote_name": stamped,
            "existing_file_id": "",
            "resolution": f"kept_both_renamed_to_{stamped}",
        }

    def resumable_upload(
        self,
        local_file: Path,
        *,
        local_sha256: str,
        folder_id: str,
        conflict_policy: str = "keep_both",
        chunk_size: int = RESUMABLE_CHUNK_BYTES,
        max_retries: int = 3,
        progress_cb: Callable[[int, int], None] | None = None,
    ) -> dict[str, Any]:
        """Upload `local_file` using Google Drive's resumable upload protocol (`308` chunked PUTs)."""
        if not local_file.is_file():
            raise FileNotFoundError(f"Local upload file not found: {local_file}")
        if chunk_size <= 0:
            raise ValueError("chunk_size must be positive.")

        plan = self.resolve_upload_plan(
            local_file=local_file,
            local_sha256=local_sha256,
            folder_id=folder_id,
            conflict_policy=conflict_policy,
        )
        total_bytes = local_file.stat().st_size

        if plan["action"] in {"duplicate_skip", "conflict_skip"}:
            return {
                "file_id": plan["existing_file_id"],
                "remote_name": plan["remote_name"],
                "bytes_transferred": total_bytes if plan["action"] == "duplicate_skip" else 0,
                "status": "duplicate_skipped" if plan["action"] == "duplicate_skip" else "conflict_skipped",
                "conflict_resolution": plan["resolution"],
            }

        mime_type = mimetypes.guess_type(local_file.name)[0] or "application/octet-stream"
        meta: dict[str, Any] = {
            "name": plan["remote_name"],
            "appProperties": {"sha256": local_sha256},
        }
        init_method = "POST"
        init_url = f"{DRIVE_UPLOAD_URL}?uploadType=resumable"
        if plan["action"] == "update" and plan["existing_file_id"]:
            init_method = "PATCH"
            init_url = f"{DRIVE_UPLOAD_URL}/{plan['existing_file_id']}?uploadType=resumable"
        else:
            meta["parents"] = [folder_id]

        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            init_resp = client.request(
                init_method,
                init_url,
                headers=self._headers(
                    {
                        "Content-Type": "application/json; charset=UTF-8",
                        "X-Upload-Content-Type": mime_type,
                        "X-Upload-Content-Length": str(total_bytes),
                    }
                ),
                content=json.dumps(meta).encode("utf-8"),
            )
            init_resp.raise_for_status()
            session_uri = init_resp.headers.get("Location")
            if not session_uri:
                raise RuntimeError("Google Drive resumable upload did not return a Location session URI.")

            if total_bytes == 0:
                put_resp = client.put(
                    session_uri,
                    headers=self._headers({"Content-Length": "0", "Content-Range": "bytes */0"}),
                    content=b"",
                )
                put_resp.raise_for_status()
                body = put_resp.json()
                return {
                    "file_id": str(body["id"]),
                    "remote_name": plan["remote_name"],
                    "bytes_transferred": 0,
                    "status": "synced",
                    "conflict_resolution": plan["resolution"],
                }

            offset = 0
            final_body: dict[str, Any] = {}
            with local_file.open("rb") as fh:
                while offset < total_bytes:
                    fh.seek(offset)
                    chunk = fh.read(chunk_size)
                    if not chunk:
                        break
                    end_byte = offset + len(chunk) - 1
                    headers = self._headers(
                        {
                            "Content-Length": str(len(chunk)),
                            "Content-Range": f"bytes {offset}-{end_byte}/{total_bytes}",
                        }
                    )

                    resp: httpx.Response | None = None
                    last_exc: Exception | None = None
                    for attempt in range(max_retries + 1):
                        try:
                            resp = client.put(session_uri, headers=headers, content=chunk)
                            if resp.status_code in {200, 201, 308}:
                                break
                            if resp.status_code in {429, 500, 502, 503, 504} and attempt < max_retries:
                                time.sleep(0.05 * (2**attempt))
                                query_resp = client.put(
                                    session_uri,
                                    headers=self._headers(
                                        {"Content-Length": "0", "Content-Range": f"bytes */{total_bytes}"}
                                    ),
                                )
                                if query_resp.status_code == 308 and "Range" in query_resp.headers:
                                    rng = query_resp.headers["Range"]
                                    offset = int(rng.split("-")[-1]) + 1
                                continue
                            resp.raise_for_status()
                        except Exception as exc:
                            last_exc = exc
                            if attempt < max_retries:
                                time.sleep(0.05 * (2**attempt))
                            else:
                                raise
                    if resp is None:
                        raise RuntimeError(f"Resumable chunk upload failed: {last_exc}")

                    if resp.status_code == 308:
                        rng = resp.headers.get("Range", "")
                        if "-" in rng:
                            offset = int(rng.split("-")[-1]) + 1
                        else:
                            offset = end_byte + 1
                        if progress_cb:
                            progress_cb(offset, total_bytes)
                    elif resp.status_code in {200, 201}:
                        offset = total_bytes
                        final_body = resp.json()
                        if progress_cb:
                            progress_cb(total_bytes, total_bytes)
                    else:
                        resp.raise_for_status()

        return {
            "file_id": str(final_body.get("id") or plan["existing_file_id"]),
            "remote_name": str(final_body.get("name") or plan["remote_name"]),
            "bytes_transferred": total_bytes,
            "status": "synced",
            "conflict_resolution": plan["resolution"],
        }

    def download_file(self, file_id: str, destination: Path) -> int:
        """Download `file_id` (`alt=media`) to `destination` and return byte count."""
        destination.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            with client.stream(
                "GET",
                f"{DRIVE_FILES_URL}/{file_id}",
                params={"alt": "media"},
                headers=self._headers(),
            ) as resp:
                resp.raise_for_status()
                with destination.open("wb") as out:
                    for chunk in resp.iter_bytes(chunk_size=RESUMABLE_CHUNK_BYTES):
                        out.write(chunk)
                        written += len(chunk)
        return written
