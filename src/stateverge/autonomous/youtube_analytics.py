"""YouTube analytics ingestion — REAL_YOUTUBE_DATA only (Data API + optional Analytics API)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from stateverge.autonomous.db import AutonomousDB
from stateverge.autonomous.youtube_auth import YoutubeAuthError, build_youtube_service, classify_oauth_error

DATA_SOURCE = "REAL_YOUTUBE_DATA"
UNAVAILABLE = "UNAVAILABLE"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_duration_sec(iso: str) -> float:
    # PT1H2M3S
    if not iso or not iso.startswith("PT"):
        return 0.0
    import re

    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return 0.0
    h, mi, s = (int(x) if x else 0 for x in m.groups())
    return float(h * 3600 + mi * 60 + s)


def window_for_age(published_at: str | None) -> str:
    if not published_at:
        return "lifetime"
    try:
        ts = published_at.replace("Z", "+00:00")
        pub = datetime.fromisoformat(ts)
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - pub
    except Exception:
        return "lifetime"
    hours = age.total_seconds() / 3600.0
    if hours < 24:
        return "1h_partial" if hours < 6 else "24h_partial"
    if hours < 72:
        return "72h"
    if hours < 24 * 7:
        return "7d"
    if hours < 24 * 28:
        return "28d"
    return "lifetime"


def fetch_video_stats(yt, video_ids: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        if not batch:
            continue
        resp = yt.videos().list(
            part="snippet,statistics,contentDetails,status",
            id=",".join(batch),
        ).execute()
        for it in resp.get("items") or []:
            st = it.get("statistics") or {}
            sn = it.get("snippet") or {}
            cd = it.get("contentDetails") or {}
            status = it.get("status") or {}
            out.append(
                {
                    "youtube_video_id": it["id"],
                    "title": sn.get("title"),
                    "published_at": sn.get("publishedAt"),
                    "duration_sec": _parse_duration_sec(str(cd.get("duration") or "")),
                    "privacy_status": status.get("privacyStatus"),
                    "views": int(st.get("viewCount") or 0),
                    "likes": int(st.get("likeCount") or 0) if "likeCount" in st else None,
                    "comments": int(st.get("commentCount") or 0) if "commentCount" in st else None,
                    "ctr": UNAVAILABLE,
                    "retention": UNAVAILABLE,
                    "watch_time_hours": UNAVAILABLE,
                    "data_source": DATA_SOURCE,
                    "api": "youtube_data_v3_videos_list",
                }
            )
    return out


def try_analytics_api(creds) -> dict[str, Any]:
    """Probe YouTube Analytics API; never fabricate metrics."""
    try:
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError

        ya = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
        end = datetime.now(timezone.utc).date() - timedelta(days=1)
        start = end - timedelta(days=7)
        ya.reports().query(
            ids="channel==MINE",
            startDate=start.isoformat(),
            endDate=end.isoformat(),
            metrics="views",
            maxResults=1,
        ).execute()
        return {"available": True, "status": "ok"}
    except Exception as exc:
        info = classify_oauth_error(exc)
        return {
            "available": False,
            "status": UNAVAILABLE,
            "reason": info.get("kind") or type(exc).__name__,
            "detail": str(exc)[:400],
            "note": "Enable youtubeanalytics.googleapis.com + yt-analytics.readonly for CTR/retention/watch time",
        }


def backfill_channel_history(db: AutonomousDB, *, max_videos: int = 120) -> dict[str, Any]:
    """Import existing channel videos as legacy_unlinked REAL_YOUTUBE_DATA."""
    yt, meta = build_youtube_service()
    ch = yt.channels().list(part="contentDetails,statistics", mine=True).execute()
    items = ch.get("items") or []
    if not items:
        return {"ok": False, "error": "no_channel"}
    uploads = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    vids: list[str] = []
    page = None
    while len(vids) < max_videos:
        kw: dict[str, Any] = {"part": "contentDetails", "playlistId": uploads, "maxResults": 50}
        if page:
            kw["pageToken"] = page
        pl = yt.playlistItems().list(**kw).execute()
        vids.extend([it["contentDetails"]["videoId"] for it in (pl.get("items") or [])])
        page = pl.get("nextPageToken")
        if not page:
            break
    vids = vids[:max_videos]
    stats = fetch_video_stats(yt, vids)
    inserted = 0
    snapshots = 0
    for row in stats:
        db.upsert_youtube_video(
            youtube_video_id=row["youtube_video_id"],
            asset_id=None,
            title=row.get("title"),
            published_at=row.get("published_at"),
            duration_sec=row.get("duration_sec"),
            privacy_status=row.get("privacy_status"),
            legacy_unlinked=True,
            data_source=DATA_SOURCE,
            extra=row,
        )
        inserted += 1
        win = window_for_age(row.get("published_at"))
        db.record_analytics(
            youtube_video_id=row["youtube_video_id"],
            asset_id=None,
            window=win,
            views=row.get("views"),
            ctr=None,
            retention=None,
            raw={**row, "window": win, "data_source": DATA_SOURCE},
        )
        snapshots += 1
    from stateverge.autonomous.youtube_auth import get_youtube_credentials

    creds, *_ = get_youtube_credentials()
    analytics_probe = try_analytics_api(creds)
    return {
        "ok": True,
        "channel": meta,
        "channel_statistics": items[0].get("statistics"),
        "videos_imported": inserted,
        "analytics_snapshots": snapshots,
        "analytics_api": analytics_probe,
        "data_source": DATA_SOURCE,
    }


def collect_for_video(db: AutonomousDB, youtube_video_id: str, *, asset_id: str | None = None) -> dict[str, Any]:
    yt, _ = build_youtube_service()
    rows = fetch_video_stats(yt, [youtube_video_id])
    if not rows:
        return {"ok": False, "error": "video_not_found", "youtube_video_id": youtube_video_id}
    row = rows[0]
    db.upsert_youtube_video(
        youtube_video_id=youtube_video_id,
        asset_id=asset_id,
        title=row.get("title"),
        published_at=row.get("published_at"),
        duration_sec=row.get("duration_sec"),
        privacy_status=row.get("privacy_status"),
        legacy_unlinked=asset_id is None,
        data_source=DATA_SOURCE,
        extra=row,
    )
    win = window_for_age(row.get("published_at"))
    db.record_analytics(
        youtube_video_id=youtube_video_id,
        asset_id=asset_id,
        window=win,
        views=row.get("views"),
        ctr=None,
        retention=None,
        raw={**row, "window": win, "data_source": DATA_SOURCE},
    )
    return {"ok": True, "row": row, "window": win, "data_source": DATA_SOURCE}
