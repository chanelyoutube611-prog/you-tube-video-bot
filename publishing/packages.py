"""Publishing Center: metadata validation, YouTube OAuth config check, manifest packaging,
and mandatory human approval enforcement (NEVER auto-publishes).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from publishing.gate import PublishApprovalGate, PublishRequest

ALLOWED_VISIBILITIES = frozenset({"private", "unlisted", "public"})


def inspect_youtube_oauth_status(data_root: Path) -> dict[str, Any]:
    """Check whether user-managed YouTube OAuth client credentials exist outside Git.

    Never reads or prints client secrets or tokens.
    """
    oauth_dir = data_root / "config"
    client_secret_file = oauth_dir / "youtube_client_secret.json"
    token_file = oauth_dir / "youtube_token.json"

    has_secret = client_secret_file.is_file() and client_secret_file.stat().st_size > 20
    has_token = token_file.is_file() and token_file.stat().st_size > 20

    return {
        "oauth_client_secret_present": has_secret,
        "oauth_token_present": has_token,
        "expected_client_secret_path": str(client_secret_file),
        "auto_publish_allowed": False,
        "note": (
            "OAuth credentials detected locally (still gated by mandatory human approval per video)."
            if has_secret
            else "Place YouTube Data API v3 Desktop OAuth JSON at the expected path outside Git when ready for authorized uploads."
        ),
    }


def validate_publish_metadata(
    *,
    title: str,
    description: str,
    tags: list[str],
    visibility: str,
) -> list[str]:
    """Validate YouTube title, description, tags, and visibility bounds."""
    errors: list[str] = []
    clean_title = title.strip()
    if not clean_title:
        errors.append("Title cannot be empty.")
    elif len(clean_title) > 100:
        errors.append(f"Title length ({len(clean_title)}) exceeds YouTube's 100-character limit.")

    if len(description) > 5000:
        errors.append(f"Description length ({len(description)}) exceeds YouTube's 5000-character limit.")

    total_tag_chars = sum(len(t.strip()) for t in tags if t.strip())
    if total_tag_chars > 500:
        errors.append(f"Combined tag characters ({total_tag_chars}) exceed YouTube's 500-character limit.")

    if visibility not in ALLOWED_VISIBILITIES:
        errors.append(f"Visibility '{visibility}' must be one of {sorted(ALLOWED_VISIBILITIES)}.")

    return errors


def build_publish_package_manifest(
    output_dir: Path | str,
    *,
    package_id: int,
    project_id: int,
    title: str,
    description: str,
    tags: list[str],
    category_id: str,
    visibility: str,
    scheduled_publish_at: str,
    contains_synthetic_media: bool,
    video_path: str,
    thumbnail_path: str,
    subtitle_path: str,
    approved_by_human: bool,
    approved_at: datetime | None,
    reviewer_name: str = "",
) -> str:
    """Write a complete release-ready JSON manifest only after validating metadata.

    If `approved_by_human` is True, verifies the approval via `PublishApprovalGate`.
    """
    errors = validate_publish_metadata(
        title=title,
        description=description,
        tags=tags,
        visibility=visibility,
    )
    if errors:
        raise ValueError("; ".join(errors))

    gate = PublishApprovalGate()
    if approved_by_human:
        gate.assert_approved(
            PublishRequest(
                project_id=project_id,
                title=title,
                artifact_name=Path(video_path).name if video_path else f"package_{package_id}.mp4",
                approved_by_human=approved_by_human,
                approved_at=approved_at,
            )
        )

    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    manifest_file = out_root / f"publish_package_{package_id:04d}.json"

    payload = {
        "package_id": package_id,
        "project_id": project_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "youtube_metadata": {
            "title": title.strip(),
            "description": description,
            "tags": [t.strip() for t in tags if t.strip()],
            "category_id": category_id,
            "privacy_status": visibility,
            "publish_at": scheduled_publish_at or None,
            "self_declared_altered_or_synthetic_content": contains_synthetic_media,
        },
        "artifacts": {
            "video_path": video_path,
            "video_exists": bool(video_path and Path(video_path).is_file()),
            "thumbnail_path": thumbnail_path,
            "thumbnail_exists": bool(thumbnail_path and Path(thumbnail_path).is_file()),
            "subtitle_path": subtitle_path,
            "subtitle_exists": bool(subtitle_path and Path(subtitle_path).is_file()),
        },
        "governance": {
            "approved_by_human": approved_by_human,
            "approved_at": approved_at.isoformat() if approved_at else None,
            "reviewer_name": reviewer_name,
            "auto_publish_executed": False,
        },
    }
    manifest_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return str(manifest_file.resolve())
