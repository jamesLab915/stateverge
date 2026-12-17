#!/usr/bin/env python3
"""Build emotion-first publishing assets for all StateVerge music channels.

Reads each channel's emotion taxonomy + Suno catalog and emits:
  - a per-song 投放清单 CSV (song -> emotion -> YouTube title -> tags -> thumbnail -> playlist)
  - a playlists.json (one playlist per emotion bucket, with member songs)

The burn-in title card always keeps the real song name; the emotion framing
lives only in the YouTube title / description / thumbnail (search-facing layer).
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

REPO = Path("/Users/ziweizhang/StateVerge")
CONFIG = REPO / "config"
OUT = REPO / "data" / "emotion_assets"

EN_TAX = CONFIG / "stateverge_light_emotion_taxonomy.json"
ZH_TAX = CONFIG / "stateverge_music_zh_emotion_taxonomy.json"
PD_TAX = CONFIG / "stateverge_public_domain_classic_emotion_taxonomy.json"

EN_CAT = REPO / "scripts/suno/stateverge_vocal_albums_v2.json"
ZH_CAT = REPO / "scripts/suno/stateverge_music_v3_zh_catalog.json"
PD_CAT = REPO / "scripts/suno/stateverge_public_domain_classic_catalog.json"


def load(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def en_sub(title: str) -> str:
    t = str(title or "").strip()
    return t.split(" — ", 1)[1].strip() if " — " in t else t


def zh_norm(title: str) -> str:
    t = str(title or "").strip()
    t = re.sub(r"^《+|》+$", "", t)
    for sep in (" — ", " - "):
        if sep in t:
            t = t.split(sep, 1)[-1].strip()
    return t


def zh_mood(category: str) -> str:
    m = re.match(r"sv_v3_zh_(.+?)_\d+", str(category or ""))
    return m.group(1) if m else str(category or "")


def build_en(rows: list, playlists: dict):
    tax = load(EN_TAX)
    emos = tax["emotions"]
    songs = tax["songs"]
    for name, s in songs.items():
        e = emos[s["primary"]]
        rows.append({
            "channel": "EN_faith",
            "source_group": s["primary"],
            "song_title": name,
            "primary_emotion": f"{s['primary']} / {e['zh']}",
            "youtube_title": s["emotion_title"],
            "thumbnail_text": e["thumbnail_text"],
            "keywords": ", ".join(e["search_keywords"]),
            "playlist": e["playlist_name"],
        })
    for ek, e in emos.items():
        members = [n for n, s in songs.items()
                   if s["primary"] == ek or ek in s.get("secondary", [])]
        playlists.setdefault("EN_faith", {})[ek] = {
            "name": e["playlist_name"], "desc": e["playlist_desc"],
            "compilation_title": e["compilation_title"], "songs": members,
        }


def _zh_classify(tax: dict, song_title: str, album_folder: str) -> str | None:
    emos = tax.get("emotions") or {}
    best, best_score, best_order = None, 0, 999
    for ek, e in emos.items():
        hits = sum(1 for kw in (e.get("title_keywords") or []) if kw and kw in song_title)
        order = int(e.get("order") or 999)
        if hits > best_score or (hits == best_score and hits > 0 and order < best_order):
            best, best_score, best_order = ek, hits, order
    if best and best_score > 0:
        return best
    route = (tax.get("source_map") or {}).get(zh_mood(album_folder))
    return route.get("primary") if route else None


def build_zh(rows: list, playlists: dict):
    tax = load(ZH_TAX)
    emos = tax["emotions"]
    smap = tax["source_map"]
    tpl = tax["title_rules"]["youtube_title_template"]
    cat = load(ZH_CAT)
    members: dict[str, list] = {}
    for album in cat:
        mood = zh_mood(album.get("category"))
        if mood not in smap:
            continue
        for v in album.get("prompt_variants") or []:
            title = zh_norm(v.get("title"))
            if not title:
                continue
            bucket = _zh_classify(tax, title, str(album.get("category") or ""))
            if not bucket:
                continue
            e = emos[bucket]
            kws = " ".join(e["search_keywords"][:3])
            route = smap.get(mood, {})
            yt = tpl.format(hook=e["hook"], song_title=title, keywords=kws)[:90]
            rows.append({
                "channel": "ZH",
                "source_group": f"{mood}->{bucket}",
                "song_title": title,
                "primary_emotion": f"{bucket} / {e['zh']}",
                "youtube_title": yt,
                "thumbnail_text": e["thumbnail_text"],
                "keywords": ", ".join(e["search_keywords"]),
                "playlist": e["playlist_name"],
            })
            members.setdefault(bucket, []).append(title)
            for sec in route.get("also", []):
                members.setdefault(sec, []).append(title)
    for ek, e in emos.items():
        playlists.setdefault("ZH", {})[ek] = {
            "name": e["playlist_name"], "desc": e["playlist_desc"],
            "compilation_title": e["compilation_title"],
            "song_count": len(members.get(ek, [])),
        }


def build_pd(rows: list, playlists: dict):
    tax = load(PD_TAX)
    emos = tax["emotions"]
    smap = tax["source_map"]
    tpl = tax["title_rules"]["youtube_title_template"]
    tmap_path = CONFIG / "stateverge_public_domain_classic_title_map.json"
    tmap = load(tmap_path)
    members: dict[str, list] = {}
    for key, info in sorted(tmap.items()):
        folder = key.split("/", 1)[0]
        route = smap.get(folder)
        if not route:
            continue
        bucket = route["primary"]
        e = emos[bucket]
        title = info.get("song_title") or ""
        kws = ", ".join(e["search_keywords"][:2])
        yt = tpl.format(song_title=title, use_case_phrase=e["use_case_phrase"], keywords=kws)
        if len(yt) > 100:
            yt = tpl.format(song_title=title, use_case_phrase=e["use_case_phrase"], keywords=e["search_keywords"][0])[:100]
        rows.append({
            "channel": "PD_classic",
            "source_group": f"{folder}->{bucket}",
            "song_title": title,
            "primary_emotion": f"{bucket} / {e['en']}",
            "youtube_title": yt,
            "thumbnail_text": e["thumbnail_text"],
            "keywords": ", ".join(e["search_keywords"]),
            "playlist": e["playlist_name"],
        })
        members.setdefault(bucket, []).append(title)
        for sec in route.get("also", []):
            members.setdefault(sec, []).append(title)
    for ek, e in emos.items():
        playlists.setdefault("PD_classic", {})[ek] = {
            "name": e["playlist_name"], "desc": e["playlist_desc"],
            "compilation_title": e["compilation_title"],
            "song_count": len(members.get(ek, [])),
        }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    playlists: dict = {}
    build_en(rows, playlists)
    build_zh(rows, playlists)
    build_pd(rows, playlists)

    cols = ["channel", "source_group", "song_title", "primary_emotion",
            "youtube_title", "thumbnail_text", "keywords", "playlist"]
    csv_path = OUT / "emotion_publish_plan.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    (OUT / "playlists.json").write_text(
        json.dumps(playlists, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    by_ch: dict[str, int] = {}
    for r in rows:
        by_ch[r["channel"]] = by_ch.get(r["channel"], 0) + 1
    print(f"rows: {len(rows)}  -> {csv_path}")
    for ch, n in by_ch.items():
        print(f"  {ch}: {n}")
    print(f"playlists -> {OUT / 'playlists.json'}")


if __name__ == "__main__":
    main()
