"""YouTube Data API v3, YouTube Analytics API v2, real historical dataset importer,
and human-approval-gated resumable upload preparation.

Governance Invariants:
- NEVER auto-publishes (`ALLOW_AUTO_PUBLISH=false` is enforced by `Settings` and `PublishApprovalGate`).
- Batches `videos.list` calls up to 50 IDs per request (1 quota unit per 50 videos).
- Explicitly distinguishes real historical YouTube datasets (`is_synthetic=False`) from
  synthetic benchmarks and enforces point-in-time anti-leakage (`outcome_timestamp > prediction_timestamp`).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import median
from typing import Any

import httpx
from sqlalchemy.orm import Session

from config.oauth import ensure_valid_access_token, get_oauth_status
from database.models import (
    BacktestDataset,
    ChannelAnalyticsSnapshot,
    PublishApproval,
    PublishPackage,
)
from intelligence.backtesting import parse_and_validate_dataset
from publishing.gate import PublishApprovalGate, PublishRequest
from publishing.packages import validate_publish_metadata

YOUTUBE_DATA_BASE = "https://www.googleapis.com/youtube/v3"
YOUTUBE_UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
YOUTUBE_ANALYTICS_REPORTS_URL = "https://youtubeanalytics.googleapis.com/v2/reports"

_ISO8601_DURATION_RE = re.compile(
    r"^PT(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?$"
)


def parse_iso8601_duration_seconds(duration_iso: str) -> int:
    """Parse YouTube `contentDetails.duration` (e.g. `PT12M34S`, `PT48S`) into seconds."""
    m = _ISO8601_DURATION_RE.match((duration_iso or "").strip())
    if not m:
        return 0
    hours = int(m.group("hours") or 0)
    minutes = int(m.group("minutes") or 0)
    seconds = int(m.group("seconds") or 0)
    return hours * 3600 + minutes * 60 + seconds


class YouTubeApiClient:
    """Authorized YouTube Data API v3 & YouTube Analytics API v2 client built on `httpx`."""

    def __init__(
        self,
        access_token: str,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 20.0,
    ) -> None:
        if not access_token.strip():
            raise ValueError("YouTubeApiClient requires a non-empty OAuth access token.")
        self._token = access_token.strip()
        self._transport = transport
        self._timeout = timeout

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        base = {"Authorization": f"Bearer {self._token}"}
        if extra:
            base.update(extra)
        return base

    def get_my_channel_info(self) -> dict[str, Any]:
        """Fetch authorized creator channel profile, stats, and uploads playlist ID."""
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            resp = client.get(
                f"{YOUTUBE_DATA_BASE}/channels",
                params={"part": "snippet,statistics,contentDetails", "mine": "true"},
                headers=self._headers(),
            )
            resp.raise_for_status()
            items = resp.json().get("items") or []
        if not items:
            raise RuntimeError("No YouTube channel found for the authorized Google account.")
        ch = items[0]
        snip = ch.get("snippet") or {}
        stats = ch.get("statistics") or {}
        rel = ((ch.get("contentDetails") or {}).get("relatedPlaylists") or {})
        return {
            "channel_id": str(ch.get("id") or ""),
            "title": str(snip.get("title") or ""),
            "custom_url": str(snip.get("customUrl") or ""),
            "published_at": str(snip.get("publishedAt") or ""),
            "subscriber_count": int(stats.get("subscriberCount") or 0),
            "view_count": int(stats.get("viewCount") or 0),
            "video_count": int(stats.get("videoCount") or 0),
            "uploads_playlist_id": str(rel.get("uploads") or ""),
        }

    def fetch_videos_by_ids(self, video_ids: list[str]) -> list[dict[str, Any]]:
        """Batch-fetch video metadata, duration, and statistics (up to 50 IDs per 1-unit call)."""
        clean_ids = [v.strip() for v in video_ids if v.strip()]
        results: list[dict[str, Any]] = []
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            for start in range(0, len(clean_ids), 50):
                batch = clean_ids[start : start + 50]
                resp = client.get(
                    f"{YOUTUBE_DATA_BASE}/videos",
                    params={
                        "part": "snippet,contentDetails,statistics",
                        "id": ",".join(batch),
                    },
                    headers=self._headers(),
                )
                resp.raise_for_status()
                for item in resp.json().get("items") or []:
                    snip = item.get("snippet") or {}
                    cd = item.get("contentDetails") or {}
                    st = item.get("statistics") or {}
                    dur_s = parse_iso8601_duration_seconds(str(cd.get("duration") or ""))
                    results.append(
                        {
                            "video_id": str(item.get("id") or ""),
                            "channel_id": str(snip.get("channelId") or ""),
                            "channel_title": str(snip.get("channelTitle") or ""),
                            "title": str(snip.get("title") or "Untitled"),
                            "published_at": str(snip.get("publishedAt") or ""),
                            "tags": list(snip.get("tags") or []),
                            "duration_seconds": dur_s,
                            "video_format": "shorts" if 0 < dur_s <= 60 else "long_form",
                            "views": int(st.get("viewCount") or 0),
                            "likes": int(st.get("likeCount") or 0),
                            "comments": int(st.get("commentCount") or 0),
                        }
                    )
        return results

    def fetch_channel_upload_videos(
        self,
        *,
        uploads_playlist_id: str | None = None,
        max_results: int = 50,
    ) -> list[dict[str, Any]]:
        """Retrieve recent videos from `uploads_playlist_id` (or authorized user's uploads)."""
        playlist_id = uploads_playlist_id
        if not playlist_id:
            ch = self.get_my_channel_info()
            playlist_id = ch["uploads_playlist_id"]
        if not playlist_id:
            return []

        video_ids: list[str] = []
        page_token: str | None = None
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            while len(video_ids) < max_results:
                params: dict[str, Any] = {
                    "part": "contentDetails",
                    "playlistId": playlist_id,
                    "maxResults": min(50, max_results - len(video_ids)),
                }
                if page_token:
                    params["pageToken"] = page_token
                resp = client.get(
                    f"{YOUTUBE_DATA_BASE}/playlistItems",
                    params=params,
                    headers=self._headers(),
                )
                resp.raise_for_status()
                body = resp.json()
                for it in body.get("items") or []:
                    vid = str(((it.get("contentDetails") or {}).get("videoId")) or "")
                    if vid:
                        video_ids.append(vid)
                page_token = body.get("nextPageToken")
                if not page_token:
                    break

        return self.fetch_videos_by_ids(video_ids)

    def fetch_analytics_report(
        self,
        *,
        start_date: str,
        end_date: str,
        max_results: int = 25,
    ) -> list[dict[str, Any]]:
        """Query YouTube Analytics API v2 per-video retention, watch time, and subscriber gains."""
        metrics = "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,likes,comments"
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            resp = client.get(
                YOUTUBE_ANALYTICS_REPORTS_URL,
                params={
                    "ids": "channel==MINE",
                    "startDate": start_date,
                    "endDate": end_date,
                    "metrics": metrics,
                    "dimensions": "video",
                    "sort": "-views",
                    "maxResults": max_results,
                },
                headers=self._headers(),
            )
            resp.raise_for_status()
            body = resp.json()

        headers = [str(h.get("name") or "") for h in (body.get("columnHeaders") or [])]
        parsed: list[dict[str, Any]] = []
        for row in body.get("rows") or []:
            mapped = dict(zip(headers, row))
            parsed.append(
                {
                    "youtube_video_id": str(mapped.get("video") or ""),
                    "views": int(mapped.get("views") or 0),
                    "watch_time_hours": round(float(mapped.get("estimatedMinutesWatched") or 0.0) / 60.0, 2),
                    "avg_view_duration_sec": float(mapped.get("averageViewDuration") or 0.0),
                    "avg_percentage_viewed": float(mapped.get("averageViewPercentage") or 0.0),
                    "subscribers_gained": int(mapped.get("subscribersGained") or 0),
                    "likes": int(mapped.get("likes") or 0),
                    "comments": int(mapped.get("comments") or 0),
                }
            )
        return parsed


def sync_authorized_youtube_analytics(
    db: Session,
    data_root: Path,
    *,
    start_date: str = "2026-01-01",
    end_date: str = "2026-12-31",
    project_id: int | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Sync authorized channel info, video stats, and Analytics API retention into SQLite."""
    token = ensure_valid_access_token(data_root, "youtube", transport=transport)
    client = YouTubeApiClient(token, transport=transport)
    channel = client.get_my_channel_info()
    videos = client.fetch_channel_upload_videos(
        uploads_playlist_id=channel["uploads_playlist_id"], max_results=50
    )

    analytics_by_id: dict[str, dict[str, Any]] = {}
    analytics_available = False
    try:
        for row in client.fetch_analytics_report(start_date=start_date, end_date=end_date):
            analytics_by_id[row["youtube_video_id"]] = row
        analytics_available = True
    except Exception:
        analytics_available = False

    stored_count = 0
    for vid in videos:
        an = analytics_by_id.get(vid["video_id"], {})
        snap = ChannelAnalyticsSnapshot(
            project_id=project_id,
            youtube_video_id=vid["video_id"],
            video_title=vid["title"][:240],
            video_format=vid["video_format"],
            topic_label=(vid["tags"][0][:120] if vid["tags"] else "general"),
            views=int(an.get("views", vid["views"])),
            watch_time_hours=float(an.get("watch_time_hours", 0.0)),
            avg_view_duration_sec=float(an.get("avg_view_duration_sec", 0.0)),
            avg_percentage_viewed=(
                float(an["avg_percentage_viewed"]) if "avg_percentage_viewed" in an else None
            ),
            subscribers_gained=int(an.get("subscribers_gained", 0)),
            likes=int(an.get("likes", vid["likes"])),
            comments=int(an.get("comments", vid["comments"])),
            ctr_pct=None,
            source="youtube_oauth_api",
        )
        db.add(snap)
        stored_count += 1

    db.commit()
    return {
        "channel": channel,
        "videos_synced": stored_count,
        "analytics_api_enriched": analytics_available,
    }


def pair_historical_snapshots_for_backtest(
    snapshots: list[dict[str, Any]],
    *,
    default_niche: str = "imported_youtube",
) -> dict[str, Any]:
    """Pair multi-timestamp real YouTube collection snapshots (`t_early` -> `t_later` per `video_id`)
    into strictly point-in-time historical backtest records without inventing future views.

    Accepts either:
    - Already-paired records containing `prediction_timestamp` & `outcome_timestamp`, OR
    - Raw timestamped collection snapshots containing `video_id`, `collected_at`, `views`, `channel_id`, `title`.
    """
    already_paired: list[dict[str, Any]] = []
    by_video: dict[str, list[dict[str, Any]]] = {}

    for item in snapshots:
        if "prediction_timestamp" in item and "outcome_timestamp" in item and "realized_future_views" in item:
            already_paired.append(item)
        elif "video_id" in item and "collected_at" in item and "views" in item:
            by_video.setdefault(str(item["video_id"]), []).append(item)

    if by_video:
        # Compute point-in-time channel medians only from observations available at or before t_early
        all_raw = [row for rows in by_video.values() for row in rows]
        for vid, obs_list in by_video.items():
            ordered = sorted(obs_list, key=lambda x: str(x["collected_at"]))
            if len(ordered) < 2:
                continue
            early = ordered[0]
            later = ordered[-1]
            if str(later["collected_at"]) <= str(early["collected_at"]):
                continue
            ch_id = str(early.get("channel_id") or "unknown_channel")
            prior_ch_views = [
                int(r["views"])
                for r in all_raw
                if str(r.get("channel_id") or "unknown_channel") == ch_id
                and str(r["collected_at"]) <= str(early["collected_at"])
            ]
            ch_med = max(1, int(median(prior_ch_views))) if prior_ch_views else max(1, int(early["views"]))
            already_paired.append(
                {
                    "video_id": vid,
                    "title": str(early.get("title") or vid),
                    "niche": str(early.get("niche") or default_niche),
                    "channel_id": ch_id,
                    "channel_subscribers": early.get("channel_subscribers"),
                    "prediction_timestamp": str(early["collected_at"]),
                    "video_age_days": float(early.get("video_age_days") or 7.0),
                    "observed_views": int(early["views"]),
                    "channel_median_views": ch_med,
                    "saturation_estimate": float(early.get("saturation_estimate") or 50.0),
                    "production_feasibility": float(early.get("production_feasibility") or 75.0),
                    "outcome_timestamp": str(later["collected_at"]),
                    "realized_future_views": int(later["views"]),
                }
            )

    parsed = parse_and_validate_dataset(already_paired)
    n_valid = parsed["valid_record_count"]
    unique_channels = len({r["channel_id"] for r in parsed["records"]})
    limitations: list[str] = []
    if n_valid < 30:
        limitations.append(
            f"Small historical sample ({n_valid} paired snapshots): Precision@K and Spearman correlation have wide confidence intervals."
        )
    if unique_channels < 3:
        limitations.append(
            f"Limited channel diversity ({unique_channels} channel(s)): cross-channel median generalization is constrained."
        )
    parsed["confidence_limitations"] = limitations
    parsed["unique_channels"] = unique_channels
    return parsed


def import_real_youtube_historical_dataset(
    db: Session,
    *,
    name: str,
    snapshots: list[dict[str, Any]],
    provenance_note: str = "Real timestamped YouTube historical snapshots",
) -> dict[str, Any]:
    """Validate and store a REAL (`is_synthetic=False`) historical YouTube backtest dataset."""
    paired = pair_historical_snapshots_for_backtest(snapshots)
    if paired["valid_record_count"] == 0:
        raise ValueError(
            "No valid two-horizon historical records found. Provide paired (`prediction_timestamp` < `outcome_timestamp`) "
            "records or at least two timestamped `collected_at` snapshots per `video_id`."
        )

    ds = BacktestDataset(
        name=name.strip(),
        source_type="youtube_historical_real",
        is_synthetic=False,
        record_count=paired["total_input_records"],
        valid_record_count=paired["valid_record_count"],
        duplicate_count=paired["duplicate_count"],
        missing_field_count=paired["missing_field_count"],
        earliest_timestamp=paired["earliest_timestamp"],
        latest_timestamp=paired["latest_timestamp"],
        records_json=json.dumps(paired["records"]),
        provenance_note=provenance_note,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return {
        "dataset_id": ds.id,
        "name": ds.name,
        "is_synthetic": False,
        "valid_record_count": ds.valid_record_count,
        "unique_channels": paired["unique_channels"],
        "confidence_limitations": paired["confidence_limitations"],
    }


def prepare_approved_youtube_upload(
    db: Session,
    data_root: Path,
    *,
    package_id: int,
    execute_remote_init: bool = False,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Validate metadata, enforce `PublishApprovalGate` (`approved_by_human=True`), and prepare
    a YouTube Data API v3 resumable `videos.insert` request. NEVER auto-publishes.
    """
    pkg = db.get(PublishPackage, package_id)
    if pkg is None:
        raise FileNotFoundError(f"PublishPackage #{package_id} not found.")

    approval = db.get(PublishApproval, pkg.approval_id) if pkg.approval_id else None
    gate = PublishApprovalGate()
    gate.assert_approved(
        PublishRequest(
            project_id=pkg.project_id,
            title=pkg.title,
            artifact_name=Path(pkg.video_path).name if pkg.video_path else f"package_{pkg.id}.mp4",
            approved_by_human=bool(approval and approval.approved_by_human),
            approved_at=approval.approved_at if approval else None,
        )
    )

    tags = json.loads(pkg.tags_json or "[]")
    errors = validate_publish_metadata(
        title=pkg.title,
        description=pkg.description,
        tags=tags,
        visibility=pkg.visibility,
    )
    if errors:
        raise ValueError("; ".join(errors))

    api_body: dict[str, Any] = {
        "snippet": {
            "title": pkg.title.strip(),
            "description": pkg.description,
            "tags": tags,
            "categoryId": pkg.category_id or "27",
        },
        "status": {
            "privacyStatus": pkg.visibility,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": bool(pkg.contains_synthetic_media),
        },
    }
    if pkg.scheduled_publish_at.strip() and pkg.visibility == "private":
        api_body["status"]["publishAt"] = pkg.scheduled_publish_at.strip()

    oauth = get_oauth_status(data_root, "youtube")
    has_upload_scope = "https://www.googleapis.com/auth/youtube.upload" in oauth.get("granted_scopes", [])

    resumable_session_uri = ""
    if execute_remote_init:
        if not oauth["authorized"] or not has_upload_scope:
            raise PermissionError(
                "YouTube OAuth with `youtube.upload` scope is not authorized. Authorize OAuth first."
            )
        video_file = Path(pkg.video_path)
        if not video_file.is_file():
            raise FileNotFoundError(f"Package video file not found: {video_file}")
        token = ensure_valid_access_token(data_root, "youtube", transport=transport)
        with httpx.Client(transport=transport, timeout=20.0) as client:
            resp = client.post(
                f"{YOUTUBE_UPLOAD_URL}?uploadType=resumable&part=snippet,status",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Type": "video/mp4",
                    "X-Upload-Content-Length": str(video_file.stat().st_size),
                },
                content=json.dumps(api_body).encode("utf-8"),
            )
            resp.raise_for_status()
            resumable_session_uri = str(resp.headers.get("Location") or "")
        pkg.upload_status = "resumable_session_initialized"
        pkg.oauth_configured = True
        db.commit()

    return {
        "package_id": pkg.id,
        "approved_by_human": True,
        "reviewer_name": approval.reviewer_name if approval else "",
        "auto_publish_executed": False,
        "oauth_authorized": oauth["authorized"],
        "upload_scope_granted": has_upload_scope,
        "youtube_api_payload": api_body,
        "resumable_session_initialized": bool(resumable_session_uri),
    }
