#!/usr/bin/env python3
"""Apply SEO-optimized YouTube titles to all StateVerge Music 国语 uploads."""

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
SEO_CFG = REPO / "config" / "stateverge_music_zh_seo_monthly.json"
DEFAULT_TOKEN = REPO / "data" / "youtube" / "token_music_zh.json"
DEFAULT_OUT = REPO / "data" / "youtube_music_zh_analytics" / "title_seo_applied"

_SCRIPT_DIR = REPO / "scripts" / "nyc_auto"
for p in (REPO / "scripts", _SCRIPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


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


def infer_scene(song_title: str, album_folder: str = "") -> str:
    t = song_title or ""
    album = album_folder or ""
    if any(k in t for k in ("机场", "车站", "渡轮", "告别", "离别", "旅程", "远行", "思乡")):
        return "ferry_farewell_journey"
    if any(k in t for k in ("距离", "思念", "远星", "彼岸")) and any(
        k in t for k in ("独自", "轻轻", "若", "远")
    ):
        return "ferry_farewell_journey"
    if any(k in t for k in ("午夜", "城市", "深夜", "失眠")):
        return "midnight_city_insomnia"
    if any(k in t for k in ("雨夜", "窗边", "雨敲", "咖啡馆")):
        return "rainy_window_farewell"
    if any(k in t for k in ("海边", "海滩", "海浪", "日出", "天际", "山间", "公路", "日落")):
        return "open_road_forward"
    if "healing" in album:
        return "rainy_window_farewell"
    return "default"


def _is_music_video(row: dict[str, Any], current_title: str) -> bool:
    if row.get("audio_key") or row.get("song_title") or row.get("public_title"):
        return True
    if "华语原创" in current_title or re.search(r"[\u4e00-\u9fff]", current_title):
        return True
    return False


def _should_skip_video(row: dict[str, Any], current_title: str) -> str | None:
    if not _is_music_video(row, current_title):
        return "not_music_video"
    low = current_title.lower()
    if "side hustle" in low or "ai " in low[:20]:
        return "foreign_non_music"
    return None


def build_seo_title(row: dict[str, Any], cfg: dict[str, Any]) -> str:
    song = str(
        row.get("public_title") or row.get("song_title") or row.get("youtube_title") or ""
    ).strip()
    song = re.sub(r"^《+|》+$", "", song)
    song = re.sub(r"\s*\|\s*华语原创\s*MV\s*$", "", song)
    artist = str(row.get("artist_id") or row.get("artist") or "James-SV").strip()
    if artist.lower().startswith("james"):
        artist = "James-SV"
    elif artist.lower().startswith("fiona"):
        artist = "Fiona-SV"

    scene = str(row.get("playlist_id") or "").strip()
    if not scene or scene == "default":
        scene = infer_scene(song, str(row.get("album_folder") or ""))

    templates: dict[str, str] = cfg.get("title_templates") or {}
    tpl = templates.get(scene) or templates.get("default") or "「{song_title}」· 国语原创MV · {artist}"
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
    ap = argparse.ArgumentParser(description="Apply SEO titles to StateVerge Music 国语")
    ap.add_argument("--apply", action="store_true", help="Push title updates to YouTube")
    ap.add_argument("--token", type=Path, default=DEFAULT_TOKEN)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    cfg = _load_cfg()
    ledger_path = Path(str(cfg.get("ledger_path") or ""))
    ledger_by_vid = _load_ledger(ledger_path)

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
        if not row.get("song_title") and not row.get("public_title"):
            row["song_title"] = re.sub(r"^《+|》+$", "", current)
            row["song_title"] = re.sub(r"\s*\|\s*华语原创\s*MV\s*$", "", row["song_title"]).strip()
        proposed = build_seo_title(row, cfg)
        if proposed == current:
            continue
        plan.append(
            {
                "video_id": vid,
                "current_title": current,
                "new_title": proposed,
                "scene": infer_scene(
                    str(row.get("public_title") or row.get("song_title") or ""),
                    str(row.get("album_folder") or ""),
                ),
            }
        )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_path = args.out_dir / f"title_seo_plan_{stamp}.json"
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "channel": cfg.get("channel_title"),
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
        print(f"Skipped (non-music): {len(skipped)}")
        for s in skipped:
            print(f"  - {s['video_id']}: {s['title'][:60]} ({s['reason']})")
    for item in plan:
        print(f"\n[{item['video_id']}] scene={item['scene']}")
        print(f"  旧: {item['current_title']}")
        print(f"  新: {item['new_title']}")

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
            time.sleep(0.4)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAILED {vid}: {exc}", file=sys.stderr)

    if ledger_path.is_file() and ledger_by_vid:
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
        entries = data.get("entries") or {}
        for vid, row in ledger_by_vid.items():
            key = row.get("audio_key")
            if key and key in entries and row.get("youtube_title"):
                entries[key]["youtube_title"] = row["youtube_title"]
        ledger_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"\nDone: updated {ok}, failed {failed}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
