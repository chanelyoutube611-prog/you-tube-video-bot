"""YouTube Analytics aggregation: real SQLite metrics, Long-Form vs Shorts comparison,
topic performance leaderboard, and quota-aware public video stats sync.
"""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import ChannelAnalyticsSnapshot


def summarize_channel_analytics(db: Session) -> dict[str, Any]:
    """Aggregate real recorded analytics snapshots from SQLite (never invents metrics)."""
    rows = list(
        db.scalars(
            select(ChannelAnalyticsSnapshot).order_by(ChannelAnalyticsSnapshot.captured_at.desc())
        ).all()
    )
    if not rows:
        return {
            "total_videos_tracked": 0,
            "total_views": 0,
            "total_watch_time_hours": 0.0,
            "total_subscribers_gained": 0,
            "average_retention_pct": None,
            "average_ctr_pct": None,
            "format_comparison": {
                "long_form": {"count": 0, "views": 0, "avg_views": 0.0, "watch_time_hours": 0.0, "subscribers": 0, "avg_retention_pct": None},
                "shorts": {"count": 0, "views": 0, "avg_views": 0.0, "watch_time_hours": 0.0, "subscribers": 0, "avg_retention_pct": None},
            },
            "topic_performance": [],
            "top_videos": [],
        }

    total_views = sum(r.views for r in rows)
    total_wt = round(sum(r.watch_time_hours for r in rows), 2)
    total_subs = sum(r.subscribers_gained for r in rows)
    ret_vals = [r.avg_percentage_viewed for r in rows if r.avg_percentage_viewed is not None]
    ctr_vals = [r.ctr_pct for r in rows if r.ctr_pct is not None]

    def _fmt_summary(subset: list[ChannelAnalyticsSnapshot]) -> dict[str, Any]:
        if not subset:
            return {
                "count": 0,
                "views": 0,
                "avg_views": 0.0,
                "watch_time_hours": 0.0,
                "subscribers": 0,
                "avg_retention_pct": None,
            }
        v_sum = sum(x.views for x in subset)
        r_sub = [x.avg_percentage_viewed for x in subset if x.avg_percentage_viewed is not None]
        return {
            "count": len(subset),
            "views": v_sum,
            "avg_views": round(v_sum / len(subset), 1),
            "watch_time_hours": round(sum(x.watch_time_hours for x in subset), 2),
            "subscribers": sum(x.subscribers_gained for x in subset),
            "avg_retention_pct": round(sum(r_sub) / len(r_sub), 2) if r_sub else None,
        }

    long_rows = [r for r in rows if r.video_format == "long_form"]
    short_rows = [r for r in rows if r.video_format == "shorts"]

    topics: dict[str, list[ChannelAnalyticsSnapshot]] = {}
    for r in rows:
        topics.setdefault(r.topic_label or "general", []).append(r)

    topic_perf = sorted(
        [
            {
                "topic": topic,
                "video_count": len(items),
                "total_views": sum(i.views for i in items),
                "avg_views": round(sum(i.views for i in items) / len(items), 1),
                "watch_time_hours": round(sum(i.watch_time_hours for i in items), 2),
                "subscribers_gained": sum(i.subscribers_gained for i in items),
            }
            for topic, items in topics.items()
        ],
        key=lambda x: x["avg_views"],
        reverse=True,
    )

    top_videos = [
        {
            "id": r.id,
            "youtube_video_id": r.youtube_video_id,
            "video_title": r.video_title,
            "video_format": r.video_format,
            "topic_label": r.topic_label,
            "views": r.views,
            "watch_time_hours": r.watch_time_hours,
            "avg_percentage_viewed": r.avg_percentage_viewed,
            "subscribers_gained": r.subscribers_gained,
        }
        for r in sorted(rows, key=lambda x: x.views, reverse=True)[:10]
    ]

    return {
        "total_videos_tracked": len(rows),
        "total_views": total_views,
        "total_watch_time_hours": total_wt,
        "total_subscribers_gained": total_subs,
        "average_retention_pct": round(sum(ret_vals) / len(ret_vals), 2) if ret_vals else None,
        "average_ctr_pct": round(sum(ctr_vals) / len(ctr_vals), 2) if ctr_vals else None,
        "format_comparison": {
            "long_form": _fmt_summary(long_rows),
            "shorts": _fmt_summary(short_rows),
        },
        "topic_performance": topic_perf,
        "top_videos": top_videos,
    }


def fetch_public_youtube_video_stats(
    video_ids: list[str],
    api_key: str,
) -> list[dict[str, Any]]:
    """Batch-fetch public view/like/comment counts using 1 YouTube Data API quota unit per 50 IDs."""
    clean_ids = [v.strip() for v in video_ids if v.strip()][:50]
    if not clean_ids or not api_key.strip():
        return []

    resp = httpx.get(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "snippet,statistics", "id": ",".join(clean_ids), "key": api_key.strip()},
        timeout=15.0,
    )
    resp.raise_for_status()
    items = resp.json().get("items", [])
    results: list[dict[str, Any]] = []
    for it in items:
        snip = it.get("snippet") or {}
        st = it.get("statistics") or {}
        results.append(
            {
                "youtube_video_id": str(it.get("id", "")),
                "video_title": str(snip.get("title", "Untitled")),
                "views": int(st.get("viewCount") or 0),
                "likes": int(st.get("likeCount") or 0),
                "comments": int(st.get("commentCount") or 0),
            }
        )
    return results
