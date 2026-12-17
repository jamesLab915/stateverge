#!/usr/bin/env python3
"""Retroactively rewrite already-published YouTube titles to the emotion-first logic.

Reads each music channel's publish ledger, recomputes the emotion title from the
channel's emotion taxonomy, and updates the live video title via YouTube Data API.
Only the title changes — description / tags / category are fetched and preserved.

Usage:
    update_published_titles.py [--apply] [--channel en,zh,pd]
Default is a dry run (prints old -> new for every published video).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path("/Users/ziweizhang/StateVerge")
NYC = REPO / "scripts" / "nyc_auto"
for p in (str(REPO), str(NYC)):
    if p not in sys.path:
        sys.path.insert(0, p)

CONFIG = REPO / "config"
SECRETS = REPO / ".secrets/youtube/client_secrets.json"

CHANNELS = {
    "en": {
        "ledger": Path("/Volumes/SV_CACHE/stateverge_music_channel_auto/ledger/mv_publish_ledger.json"),
        "token": REPO / "data/youtube/token_music.json",
        "taxonomy": CONFIG / "stateverge_light_emotion_taxonomy.json",
        "kind": "song_members",
        "footer": "🎧 Original worship music from StateVerge Music · James-SV & Fiona-SV · filmed across New York City.",
        "brand_hashtags": ["#StateVergeMusic", "#WorshipMusic", "#PrayerMusic"],
    },
    "zh": {
        "ledger": Path("/Volumes/SV_CACHE/stateverge_music_zh_channel_auto/ledger/mv_publish_ledger.json"),
        "token": REPO / "data/youtube/token_music_zh.json",
        "taxonomy": CONFIG / "stateverge_music_zh_emotion_taxonomy.json",
        "kind": "zh_mood",
        "footer": "🎧 StateVerge Music 国语原创 · James-SV · 纽约电影感 MV。",
        "brand_hashtags": ["#华语音乐", "#治愈音乐", "#StateVergeMusic"],
    },
    "pd": {
        "ledger": Path("/Volumes/SV_CACHE/stateverge_public_domain_classic_channel_auto/ledger/mv_publish_ledger.json"),
        "token": REPO / "data/youtube/token_public_domain_classic.json",
        "taxonomy": CONFIG / "stateverge_public_domain_classic_emotion_taxonomy.json",
        "kind": "pd_style",
        "footer": "🎻 Public domain composition · AI-reimagined arrangement · real NYC visuals. Altered/synthetic audio disclosed.",
        "brand_hashtags": ["#ClassicalMusic", "#StudyMusic", "#StateVerge"],
    },
}


def _en_classify(tax: dict, song_title: str, descriptor: str = "") -> str | None:
    """Pick the best faith emotion bucket from song title + the old title descriptor.

    Scores each bucket's title_keywords against the combined text, then falls back
    to descriptor cues (this channel's older catalog is mostly night/sleep worship).
    """
    emos = tax.get("emotions") or {}
    text = f"{song_title} {descriptor}".lower()
    best, best_score, best_order = None, 0, 999
    for ek, e in emos.items():
        hits = sum(1 for kw in (e.get("title_keywords") or []) if kw and kw.lower() in text)
        order = int(e.get("order") or 999)
        if hits > best_score or (hits == best_score and hits > 0 and order < best_order):
            best, best_score, best_order = ek, hits, order
    if best and best_score > 0:
        return best
    d = descriptor.lower()
    if "letting go" in d or "rest music" in d:
        return "healing"
    if "long drive" in d or "peaceful music" in d or "drive" in d:
        return "hope"
    if "morning" in d or "sunrise" in d:
        return "morning_prayer"
    return "sleep" if emos.get("sleep") else (next(iter(emos), None))


def _bucket_for(kind: str, tax: dict, song_title: str, album_folder: str, descriptor: str = "") -> str | None:
    if kind == "song_members":
        s = (tax.get("songs") or {}).get(song_title.strip())
        if s:
            return s.get("primary")
        return _en_classify(tax, song_title, descriptor)
    if kind == "zh_mood":
        return _zh_classify(tax, song_title, album_folder)
    smap = tax.get("source_map") or {}
    route = smap.get(album_folder)
    return route.get("primary") if route else None


def _hashtagify(kw: str) -> str:
    kw = kw.strip()
    if re.search(r"[\u4e00-\u9fff]", kw):
        return "#" + kw.replace(" ", "")
    return "#" + "".join(w.capitalize() for w in re.split(r"\s+", kw) if w)


def emotion_description(spec: dict, tax: dict, *, song_title: str, album_folder: str, descriptor: str = "") -> str | None:
    bucket = _bucket_for(spec["kind"], tax, song_title, album_folder, descriptor)
    if not bucket:
        return None
    e = (tax.get("emotions") or {}).get(bucket) or {}
    kws = e.get("search_keywords") or []
    tags = [_hashtagify(k) for k in kws[:4]] + list(spec.get("brand_hashtags") or [])
    tags = list(dict.fromkeys(tags))[:6]
    opener = str(e.get("playlist_desc") or "").strip()
    hooks = " ".join(x for x in (e.get("hook_0_2s"), e.get("hook_2_4s")) if x).strip()
    playlist = str(e.get("playlist_name") or "").strip()
    parts = [opener]
    if hooks:
        parts.append(hooks + ("。" if re.search(r"[\u4e00-\u9fff]", hooks) else "."))
    parts.append(f'"{song_title}"')
    parts.append(spec.get("footer", ""))
    if playlist:
        parts.append(("▶ 播放列表：" if spec["kind"] == "zh_mood" else "▶ Playlist: ") + playlist)
    parts.append(" ".join(tags))
    return "\n\n".join(p for p in parts if p).strip()


def emotion_tags(spec: dict, tax: dict, *, song_title: str, album_folder: str, descriptor: str = "") -> list[str] | None:
    bucket = _bucket_for(spec["kind"], tax, song_title, album_folder, descriptor)
    if not bucket:
        return None
    e = (tax.get("emotions") or {}).get(bucket) or {}
    base = list(e.get("search_keywords") or [])
    brand = [h.lstrip("#") for h in (spec.get("brand_hashtags") or [])]
    return list(dict.fromkeys([*base, *brand, song_title]))[:15]


def _load(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _zh_classify(tax: dict, song_title: str, album_folder: str) -> str | None:
    """Pick the best emotion bucket for a 国语 song by title keywords; fall back to mood."""
    emos = tax.get("emotions") or {}
    best, best_score, best_order = None, 0, 999
    for ek, e in emos.items():
        hits = sum(1 for kw in (e.get("title_keywords") or []) if kw and kw in song_title)
        order = int(e.get("order") or 999)
        if hits > best_score or (hits == best_score and hits > 0 and order < best_order):
            best, best_score, best_order = ek, hits, order
    if best and best_score > 0:
        return best
    m = re.match(r"sv_v3_zh_(.+?)_\d+", album_folder or "")
    key = m.group(1) if m else album_folder
    route = (tax.get("source_map") or {}).get(key)
    return route.get("primary") if route else None


def emotion_title(kind: str, tax: dict, *, song_title: str, album_folder: str, descriptor: str = "") -> str | None:
    emos = tax.get("emotions") or {}
    if kind == "song_members":
        s = (tax.get("songs") or {}).get(song_title.strip())
        if s and s.get("emotion_title"):
            return str(s.get("emotion_title")).strip()[:100]
        bucket = _en_classify(tax, song_title, descriptor)
        if not bucket:
            return None
        tpl = str((emos.get(bucket) or {}).get("generic_title") or '{song}')
        return tpl.format(song=song_title).strip()[:100]
    smap = tax.get("source_map") or {}
    tpl = str((tax.get("title_rules") or {}).get("youtube_title_template") or "{song_title}")
    if kind == "zh_mood":
        bucket = _zh_classify(tax, song_title, album_folder)
        if not bucket:
            return None
        e = emos[bucket]
        kws = " ".join((e.get("search_keywords") or [])[:3])
        return tpl.format(hook=e.get("hook", ""), song_title=song_title, keywords=kws)[:90]
    if kind == "pd_style":
        route = smap.get(album_folder)
        if not route:
            return None
        e = emos[route["primary"]]
        kws = ", ".join((e.get("search_keywords") or [])[:2])
        t = tpl.format(song_title=song_title, use_case_phrase=e.get("use_case_phrase", ""), keywords=kws)
        if len(t) > 100:
            t = tpl.format(song_title=song_title, use_case_phrase=e.get("use_case_phrase", ""),
                           keywords=(e.get("search_keywords") or [""])[0])[:100]
        return t
    return None


def _service(token: Path):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from youtube_scopes import MUSIC_SCOPES  # includes youtube.force-ssl (write)

    creds = Credentials.from_authorized_user_file(str(token), MUSIC_SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            raise SystemExit(f"Token invalid and cannot refresh: {token}")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def run_channel(ch: str, spec: dict, apply: bool, fields: set[str]) -> list[dict]:
    tax = _load(spec["taxonomy"])
    ledger = _load(spec["ledger"])
    entries = ledger.get("entries") or {}
    plan: list[dict] = []
    for r in entries.values():
        vid = r.get("youtube_video_id")
        if not vid:
            continue
        display = str(r.get("public_title") or r.get("song_title") or "").strip()
        af = str(r.get("album_folder") or "")
        new = emotion_title(spec["kind"], tax, song_title=display, album_folder=af)
        if not new:
            continue
        item = {"video_id": vid, "old": r.get("youtube_title") or "", "new": new}
        if "description" in fields:
            item["description"] = emotion_description(spec, tax, song_title=display, album_folder=af)
        if "tags" in fields:
            item["tags"] = emotion_tags(spec, tax, song_title=display, album_folder=af)
        plan.append(item)

    print(f"\n##### {ch.upper()} — {len(plan)} published videos (fields={sorted(fields)})")
    for p in plan:
        flag = "=" if p["old"] == p["new"] else ">"
        print(f"  [{p['video_id']}]\n    TITLE {flag} {p['new']}")
        if "description" in fields and p.get("description"):
            preview = p["description"].replace("\n", " ⏎ ")
            print(f"    DESC : {preview[:140]}")
        if "tags" in fields and p.get("tags"):
            print(f"    TAGS : {', '.join(p['tags'][:8])}")

    if apply and plan:
        yt = _service(spec["token"])
        for p in plan:
            cur = yt.videos().list(part="snippet", id=p["video_id"]).execute()
            items = cur.get("items") or []
            if not items:
                print(f"  WARN missing {p['video_id']}")
                continue
            snip = items[0]["snippet"]
            if "title" in fields:
                snip["title"] = p["new"][:100]
            if "description" in fields and p.get("description"):
                snip["description"] = p["description"]
            if "tags" in fields and p.get("tags"):
                snip["tags"] = p["tags"]
            yt.videos().update(part="snippet", body={"id": p["video_id"], "snippet": snip}).execute()
            print(f"  UPDATED {p['video_id']}")
    return plan


def _enumerate_uploads(yt) -> list[tuple[str, str]]:
    ch = yt.channels().list(part="contentDetails", mine=True).execute()
    up = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    out: list[tuple[str, str]] = []
    req = yt.playlistItems().list(part="contentDetails,snippet", playlistId=up, maxResults=50)
    while req is not None:
        resp = req.execute()
        for it in resp.get("items", []):
            out.append((it["contentDetails"]["videoId"], it["snippet"]["title"]))
        req = yt.playlistItems().list_next(req, resp)
    return out


def _clean_song(raw: str) -> str:
    return re.split(r"\s[-\u2013]\s", raw)[0].strip()


def run_channel_uploads(ch: str, spec: dict, apply: bool, fields: set[str]) -> list[dict]:
    """Cover ALL published songs on a channel (not just ledger rows).

    Extracts the song name from the current title (old `"Song" · ... · Sleep Music`
    format), classifies it, and rewrites. Titles that no longer start with a quote
    (already emotion-titled, or non-song b-roll/compilations) are skipped.
    """
    tax = _load(spec["taxonomy"])
    yt = _service(spec["token"])
    plan: list[dict] = []
    skipped = 0
    for vid, cur_title in _enumerate_uploads(yt):
        m = re.match(r'^\s*"([^"]+)"', cur_title)
        if not m:
            skipped += 1
            continue
        song = _clean_song(m.group(1))
        new = emotion_title(spec["kind"], tax, song_title=song, album_folder="", descriptor=cur_title)
        if not new:
            skipped += 1
            continue
        item = {"video_id": vid, "old": cur_title, "new": new, "song": song}
        if "description" in fields:
            item["description"] = emotion_description(spec, tax, song_title=song, album_folder="", descriptor=cur_title)
        if "tags" in fields:
            item["tags"] = emotion_tags(spec, tax, song_title=song, album_folder="", descriptor=cur_title)
        plan.append(item)

    print(f"\n##### {ch.upper()} uploads — {len(plan)} to retitle, {skipped} skipped (fields={sorted(fields)})")
    for p in plan:
        print(f"  [{p['video_id']}] {p['song']}\n    OLD: {p['old']}\n    NEW: {p['new']}")
        if "tags" in fields and p.get("tags"):
            print(f"    TAGS: {', '.join(p['tags'][:6])}")

    if apply and plan:
        for p in plan:
            cur = yt.videos().list(part="snippet", id=p["video_id"]).execute()
            items = cur.get("items") or []
            if not items:
                print(f"  WARN missing {p['video_id']}")
                continue
            snip = items[0]["snippet"]
            if "title" in fields:
                snip["title"] = p["new"][:100]
            if "description" in fields and p.get("description"):
                snip["description"] = p["description"]
            if "tags" in fields and p.get("tags"):
                snip["tags"] = p["tags"]
            yt.videos().update(part="snippet", body={"id": p["video_id"], "snippet": snip}).execute()
            print(f"  UPDATED {p['video_id']}")
    return plan


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--channel", default="en,zh,pd")
    ap.add_argument("--fields", default="title", help="comma list of title,description,tags")
    ap.add_argument("--source", default="ledger", choices=["ledger", "uploads"],
                    help="ledger = only ledger rows; uploads = every published song on the channel")
    args = ap.parse_args()
    fields = {f.strip() for f in args.fields.split(",") if f.strip()}
    chans = [c.strip() for c in args.channel.split(",") if c.strip()]
    total = 0
    for ch in chans:
        if ch not in CHANNELS:
            continue
        if args.source == "uploads":
            total += len(run_channel_uploads(ch, CHANNELS[ch], args.apply, fields))
        else:
            total += len(run_channel(ch, CHANNELS[ch], args.apply, fields))
    print(f"\n{'APPLIED' if args.apply else 'DRY RUN'} — {total} videos in scope")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
