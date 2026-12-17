#!/usr/bin/env python3
"""Apply SEO-optimized YouTube titles to all StateVerge Music (EN) uploads."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
SEO_CFG = REPO / "config" / "stateverge_music_en_copy_templates.json"
DEFAULT_TOKEN = REPO / "data" / "youtube" / "token_music.json"
DEFAULT_LEDGER = Path("/Volumes/SV_CACHE/stateverge_music_channel_auto/ledger/mv_publish_ledger.json")
DEFAULT_OUT = REPO / "data" / "youtube_music_en_analytics" / "title_seo_applied"

_SCRIPT_DIR = REPO / "scripts" / "nyc_auto"
for p in (REPO / "scripts", _SCRIPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

MUSIC_HINTS = (
    "music",
    "worship",
    "healing",
    "song",
    "grace",
    "prayer",
    "light",
    "waters",
    "hudson",
    "manhattan",
    "sv light",
    "stateverge",
    "rest",
    "sleep",
    "ferry",
    "ocean",
    "piano",
    "quiet",
    "faith",
    "harbor",
    "skyline",
    "dawn",
    "carry",
    "lead me",
    "stay with",
)


def _load_cfg() -> dict[str, Any]:
    return json.loads(SEO_CFG.read_text(encoding="utf-8"))


def _load_ledger(path: Path) -> dict[str, dict[str, Any]]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    by_vid: dict[str, dict[str, Any]] = {}
    for row in (data.get("entries") or {}).values():
        vid = str(row.get("youtube_video_id") or "").strip()
        if vid:
            by_vid[vid] = row
    return by_vid


def extract_song_title(current: str) -> str:
    t = current.strip()
    t = re.sub(r"\s*\|\s*Inspirational Worship Music\s*$", "", t, flags=re.I)
    t = re.sub(r"\s*\|\s*Inspirational Healing Music.*$", "", t, flags=re.I)
    t = re.sub(r"\s*\|\s*Original Healing Music.*$", "", t, flags=re.I)
    t = re.sub(r"\s*-\s*Original Healing Music.*$", "", t, flags=re.I)
    t = re.sub(r"\s*\|\s*StateVerge Light\s*$", "", t, flags=re.I)
    m = re.match(r"^Sv Light (.+?) - Healing Music for .+$", t, flags=re.I)
    if m:
        return m.group(1).strip()
    m = re.match(r"^Sv Light (.+?) \| .+$", t, flags=re.I)
    if m:
        return m.group(1).strip()
    if t.lower().startswith("sv light "):
        t = t[9:].strip()
        t = re.split(r"\s+-\s+|\s+\|\s+", t, maxsplit=1)[0].strip()
    return t.strip()


def infer_scene(song_title: str, current_title: str = "") -> str:
    blob = f"{song_title} {current_title}".lower()
    if any(k in blob for k in ("midnight", "city sleeps", "night", "manhattan", "skyline", "city lights", "nyc at night")):
        return "city_night"
    if any(k in blob for k in ("ferry", "journey", "road", "drive", "dawn", "ahead", "harbor", "long")):
        return "light_ahead"
    if any(k in blob for k in ("waters", "still", "letting go", "quiet waters", "rest my soul", "carry me")):
        return "still_waters"
    if any(k in blob for k in ("rainy", "ocean", "healing", "grace", "rest", "sleep", "piano", "resilience", "loneliness", "faith", "worship")):
        return "healing_grace"
    return "healing_grace"


def _is_music_video(row: dict[str, Any], current_title: str) -> bool:
    if row.get("audio_key") or row.get("song_title") or row.get("public_title"):
        return True
    low = current_title.lower()
    return any(h in low for h in MUSIC_HINTS)


def _should_skip_video(row: dict[str, Any], current_title: str) -> str | None:
    if not _is_music_video(row, current_title):
        return "not_music_video"
    low = current_title.lower()
    if low in {"nyc moments", "test", "private"}:
        return "generic_non_song"
    if "side hustle" in low:
        return "foreign_non_music"
    return None


def build_seo_title(row: dict[str, Any], cfg: dict[str, Any], current_title: str) -> str:
    song = str(row.get("public_title") or row.get("song_title") or "").strip()
    if not song:
        song = extract_song_title(current_title)
    artist = str(row.get("artist_id") or row.get("artist") or "James-SV").strip()
    if artist.lower().startswith("james"):
        artist = "James-SV"
    elif artist.lower().startswith("fiona"):
        artist = "Fiona-SV"

    scene = str(row.get("scene") or row.get("playlist_id") or "").strip()
    if not scene or scene not in (cfg.get("title_templates") or {}):
        scene = infer_scene(song, current_title)

    templates: dict[str, str] = cfg.get("title_templates") or {}
    default = '"{song_title}" · {artist} · Quiet Song for Rest · Sleep Music'
    tpl = templates.get(scene) or templates.get("healing_grace") or default
    title = tpl.format(song_title=song, artist=artist).strip()
    return title[:100]


def _youtube(token_path: Path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from youtube_scopes import MUSIC_SCOPES

    creds = Credentials.from_authorized_user_file(str(token_path), MUSIC_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _fetch_channel_videos(youtube, channel_id: str) -> dict[str, str]:
    ch = youtube.channels().list(part="contentDetails", id=channel_id).execute()
    items = ch.get("items") or []
    if not items:
        ch = youtube.channels().list(part="contentDetails", mine=True).execute()
        items = ch.get("items") or []
    uploads = ((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    if not uploads:
        return {}

    ids: list[str] = []
    token = None
    while True:
        resp = youtube.playlistItems().list(
            part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token
        ).execute()
        for it in resp.get("items") or []:
            vid = str((it.get("contentDetails") or {}).get("videoId") or "").strip()
            if vid:
                ids.append(vid)
        token = resp.get("nextPageToken")
        if not token:
            break

    titles: dict[str, str] = {}
    for i in range(0, len(ids), 50):
        batch = ids[i : i + 50]
        resp = youtube.videos().list(part="snippet", id=",".join(batch)).execute()
        for it in resp.get("items") or []:
            vid = str(it.get("id") or "")
            title = str(((it.get("snippet") or {}).get("title")) or "")
            if vid:
                titles[vid] = title
    return titles


def _update_title(youtube, video_id: str, new_title: str) -> None:
    resp = youtube.videos().list(part="snippet", id=video_id).execute()
    items = resp.get("items") or []
    if not items:
        raise RuntimeError(f"video_not_found:{video_id}")
    snippet = items[0].get("snippet") or {}
    snippet["title"] = new_title[:100]
    youtube.videos().update(part="snippet", body={"id": video_id, "snippet": snippet}).execute()


def main() -> int:
    ap = argparse.ArgumentParser(description="Apply SEO titles to StateVerge Music (EN)")
    ap.add_argument("--apply", action="store_true", help="Push title updates to YouTube")
    ap.add_argument("--token", type=Path, default=DEFAULT_TOKEN)
    ap.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    cfg = _load_cfg()
    ledger_by_vid = _load_ledger(args.ledger)
    token_path = args.token.expanduser()
    if not token_path.is_file():
        print(f"ERROR: token missing: {token_path}", file=sys.stderr)
        return 2

    youtube = _youtube(token_path)
    channel_id = str(cfg.get("youtube_channel_id") or "")
    yt_titles = _fetch_channel_videos(youtube, channel_id)
    print(f"Channel videos on YouTube: {len(yt_titles)}")
    print(f"Ledger entries with video_id: {len(ledger_by_vid)}")

    plan: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for vid, current in sorted(yt_titles.items()):
        row = dict(ledger_by_vid.get(vid) or {})
        row["youtube_video_id"] = vid
        skip = _should_skip_video(row, current)
        if skip:
            skipped.append({"video_id": vid, "title": current, "reason": skip})
            continue
        proposed = build_seo_title(row, cfg, current)
        if proposed == current:
            continue
        song = extract_song_title(current) if not row.get("song_title") else str(row.get("song_title"))
        plan.append(
            {
                "video_id": vid,
                "current_title": current,
                "new_title": proposed,
                "scene": infer_scene(song, current),
            }
        )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_path = args.out_dir / f"title_seo_plan_{stamp}.json"
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "channel": cfg.get("channel_name"),
        "total_videos": len(yt_titles),
        "to_update": len(plan),
        "skipped": skipped,
        "applied": args.apply,
        "changes": plan,
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Plan → {report_path}")
    print(f"Titles to update: {len(plan)} / {len(yt_titles)}")
    if skipped:
        print(f"Skipped: {len(skipped)}")
        for s in skipped:
            print(f"  - {s['video_id']}: {s['title'][:60]} ({s['reason']})")
    for item in plan[:8]:
        print(f"\n[{item['video_id']}] scene={item['scene']}")
        print(f"  旧: {item['current_title']}")
        print(f"  新: {item['new_title']}")
    if len(plan) > 8:
        print(f"\n… 另有 {len(plan) - 8} 条，见报告 JSON")

    if not plan:
        print("\nAll titles already match SEO format.")
        return 0

    if not args.apply:
        print("\nDry-run only. Re-run with --apply to update YouTube.")
        return 0

    ok = failed = 0
    for item in plan:
        vid = item["video_id"]
        try:
            _update_title(youtube, vid, item["new_title"])
            ok += 1
            print(f"OK {vid}")
            if vid in ledger_by_vid:
                ledger_by_vid[vid]["youtube_title"] = item["new_title"]
            time.sleep(0.35)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAILED {vid}: {exc}", file=sys.stderr)

    if args.ledger.is_file() and ledger_by_vid:
        data = json.loads(args.ledger.read_text(encoding="utf-8"))
        entries = data.get("entries") or {}
        for row in ledger_by_vid.values():
            key = row.get("audio_key")
            if key and key in entries and row.get("youtube_title"):
                entries[key]["youtube_title"] = row["youtube_title"]
        args.ledger.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"\nDone: updated {ok}, failed {failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
