#!/usr/bin/env python3
"""Re-title already-published videos with OpenAI-written titles (owner rule 2026-10-16).

Three explicit steps so nothing on a live channel changes by accident:

  inventory  read-only: list every upload on a channel -> data/youtube/retitle/<channel>/inventory.json
  propose    OpenAI titles for the worst-repeated / chosen videos -> proposals.json (no YouTube writes)
  apply      videos.update (50 quota units each) for proposals; originals saved first in originals.jsonl
  revert     put the original titles back from originals.jsonl

Nothing is deleted. Only the title field changes; description, tags, category and language are re-sent
unchanged because videos.update replaces the whole snippet.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
for extra in (REPO / "scripts", REPO / "scripts" / "nyc_auto"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from ai.ai_titles import TitleGenerationError, generate_titles_batch  # noqa: E402

OUT_ROOT = REPO / "data" / "youtube" / "retitle"
BATCH = 6  # ai_client truncates output at 1200 chars; six titles fit comfortably
TITLE_MAX = 95
CACHE = Path("/Volumes/SV_CACHE")

CHANNELS: dict[str, dict[str, Any]] = {
    "music": {
        "token": "data/youtube/token_music.json",
        "ledger": CACHE / "stateverge_music_channel_auto/ledger/mv_publish_ledger.json",
        "mv_kind": "mv_en",
        "short_kind": "short_en",
    },
    "zh": {
        "token": "data/youtube/token_music_zh.json",
        "ledger": CACHE / "stateverge_music_zh_channel_auto/ledger/mv_publish_ledger.json",
        "mv_kind": "mv_zh",
        "short_kind": "short_zh",
    },
    "pdc": {
        "token": "data/youtube/token_public_domain_classic.json",
        "ledger": CACHE / "stateverge_public_domain_classic_channel_auto/ledger/mv_publish_ledger.json",
        "mv_kind": "mv_pd",
        "short_kind": "short_en",
    },
    "nyc": {
        "token": "data/youtube/token.json",
        "ledger": None,
        "mv_kind": "nyc_long",
        "short_kind": "nyc_short",
    },
}


def _service(channel: str):
    from googleapiclient.discovery import build
    from youtube_token_paths import resolve_client_secrets
    from youtube_upload import _load_credentials

    creds = _load_credentials(REPO / CHANNELS[channel]["token"], resolve_client_secrets(None))
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _dur_seconds(iso: str) -> float:
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", iso or "")
    if not m:
        return 0.0
    h, mi, s = (float(x) if x else 0.0 for x in m.groups())
    return h * 3600 + mi * 60 + s


def _dir(channel: str) -> Path:
    d = OUT_ROOT / channel
    d.mkdir(parents=True, exist_ok=True)
    return d


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip().lower()


def cmd_inventory(a: argparse.Namespace) -> int:
    yt = _service(a.channel)
    ch = yt.channels().list(part="contentDetails,snippet", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids: list[str] = []
    page = None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=page).execute()
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        page = r.get("nextPageToken")
        if not page:
            break
    ids = list(dict.fromkeys(ids))  # the uploads playlist can list a video more than once
    videos: list[dict[str, Any]] = []
    for i in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,contentDetails,status", id=",".join(ids[i : i + 50])).execute()
        for v in r.get("items", []):
            sn = v["snippet"]
            videos.append(
                {
                    "id": v["id"],
                    "title": sn.get("title", ""),
                    "description": sn.get("description", ""),
                    "tags": sn.get("tags", []),
                    "categoryId": sn.get("categoryId", "22"),
                    "defaultLanguage": sn.get("defaultLanguage"),
                    "defaultAudioLanguage": sn.get("defaultAudioLanguage"),
                    "publishedAt": sn.get("publishedAt"),
                    "privacy": v["status"].get("privacyStatus"),
                    "duration_sec": _dur_seconds(v["contentDetails"].get("duration", "")),
                }
            )
    (_dir(a.channel) / "inventory.json").write_text(json.dumps(videos, ensure_ascii=False, indent=1), encoding="utf-8")
    counts = collections.Counter(_norm(v["title"]) for v in videos)
    print(f"{a.channel}: {len(videos)} videos, {len(counts)} distinct titles, channel={ch['snippet']['title']}")
    for t, n in counts.most_common(8):
        print(f"  {n:4d}x {t[:80]}")
    return 0


def _is_short(v: dict[str, Any]) -> bool:
    return v["duration_sec"] <= 180 or "#shorts" in v["title"].lower()


def _ledger_facts(channel: str) -> dict[str, dict[str, Any]]:
    path = CHANNELS[channel]["ledger"]
    if not path or not Path(path).is_file():
        return {}
    ents = json.loads(Path(path).read_text(encoding="utf-8")).get("entries", {})
    return {str(e["youtube_video_id"]): e for e in ents.values() if e.get("youtube_video_id")}


_BRAND = re.compile(r"state\s*verge[^|｜#]*|deep sleep sound|real nyc shorts", re.I)
_DJI = re.compile(r"DJI_(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})\d{2}")
_filmed: dict[str, str] = {}


def _load_filmed_times() -> None:
    """video_id -> 'YYYY-MM-DD HH:MM (time of day)' parsed from the DJI source file name in upload history."""
    import csv

    try:
        rows = list(csv.DictReader((REPO / "data/youtube/upload_history.csv").open(encoding="utf-8")))
    except OSError:
        return
    for r in rows:
        m = _DJI.search(r.get("video_path") or "")
        if r.get("status") != "success" or not m:
            continue
        y, mo, d, h, mi = m.groups()
        hh = int(h)
        part = ("pre-dawn" if hh < 6 else "morning" if hh < 11 else "midday" if hh < 15 else
                "afternoon" if hh < 17 else "evening" if hh < 20 else "night")
        _filmed[r["video_id"]] = f"{y}-{mo}-{d} {h}:{mi} ({part})"


def _item(channel: str, v: dict[str, Any], ledger: dict[str, dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    cfg = CHANNELS[channel]
    short = _is_short(v)
    kind = cfg["short_kind"] if short else cfg["mv_kind"]
    led = ledger.get(v["id"])
    facts: dict[str, Any] = {"duration_sec": round(v["duration_sec"])}
    cur = _BRAND.sub("", v["title"]).replace("#Shorts", "").strip(" |｜-·")
    if cur:
        facts["current_title_without_brand"] = cur
    lines = [l.strip() for l in v["description"].splitlines() if l.strip() and not l.strip().startswith("#")]
    if short and lines and len(lines[0]) <= 160 and not _BRAND.search(lines[0]):
        facts["on_screen_text_or_verse"] = lines[0]
    elif lines:
        facts["description_excerpt"] = _BRAND.sub("", " ".join(lines))[:240]
    filmed = _filmed.get(v["id"])
    if filmed:
        facts["filmed_local_time"] = filmed
    must: list[str] = []
    if led:
        song = str(led.get("public_title") or led.get("song_title") or "").strip()
        facts.update({"song_title": song, "artist": led.get("artist_id"), "album": led.get("album_folder")})
        if song and not short:
            must.append(song)
        if song and short:
            must.append(song)
    if short and "#Shorts" not in must:
        must.append("#Shorts")
    return kind, {"id": v["id"], "facts": facts, "must_include": must}


def cmd_propose(a: argparse.Namespace) -> int:
    d = _dir(a.channel)
    inv = json.loads((d / "inventory.json").read_text(encoding="utf-8"))
    counts = collections.Counter(_norm(v["title"]) for v in inv)
    done_ids = {json.loads(l)["id"] for l in (d / "originals.jsonl").read_text().splitlines()} if (d / "originals.jsonl").is_file() else set()
    cand = [v for v in inv if v["id"] not in done_ids and v["privacy"] in ("public", "unlisted", "private")]
    if a.before:
        cand = [v for v in cand if (v["publishedAt"] or "") < a.before]  # skip videos already given AI titles
    if a.format != "all":
        cand = [v for v in cand if _is_short(v) == (a.format == "short")]
    if a.only_repeated:
        cand = [v for v in cand if counts[_norm(v["title"])] > 1]
    # worst-repeated first; ties keep newest first
    cand.sort(key=lambda v: (-counts[_norm(v["title"])], v["publishedAt"] or ""), reverse=False)
    if a.spread and len(cand) > a.limit:  # sample across the worst groups so a pilot shows variety
        groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
        for v in cand:
            groups[_norm(v["title"])].append(v)
        picked: list[dict[str, Any]] = []
        while len(picked) < a.limit and any(groups.values()):
            for g in list(groups):
                if groups[g] and len(picked) < a.limit:
                    picked.append(groups[g].pop(0))
        cand = picked
    cand = cand[: a.limit]
    ledger = _ledger_facts(a.channel)
    _load_filmed_times()
    existing = [v["title"] for v in inv]
    by_kind: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    meta = {v["id"]: v for v in cand}
    for v in cand:
        kind, item = _item(a.channel, v, ledger)
        by_kind[kind].append(item)
    proposals: list[dict[str, Any]] = []
    failed: dict[str, str] = {}
    for kind, items in by_kind.items():
        for i in range(0, len(items), BATCH):
            chunk = items[i : i + BATCH]
            try:
                titles, problems = generate_titles_batch(
                    kind, chunk, known=existing, recent=[p["new_title"] for p in proposals][-15:], max_len=TITLE_MAX
                )
            except TitleGenerationError as exc:
                print(f"stopped: {exc}")
                break
            existing += list(titles.values())
            for vid, t in titles.items():
                proposals.append({"id": vid, "kind": kind, "old_title": meta[vid]["title"], "new_title": t,
                                  "repeat_count": counts[_norm(meta[vid]["title"])]})
            failed.update(problems)
    (d / "proposals.json").write_text(json.dumps(proposals, ensure_ascii=False, indent=1), encoding="utf-8")
    for p in proposals:
        print(f"[{p['repeat_count']}x] {p['id']}\n   OLD: {p['old_title']}\n   NEW: {p['new_title']}")
    if failed:
        print(f"\nnot retitled (kept original): {len(failed)} -> {dict(list(failed.items())[:5])}")
    print(f"\n{len(proposals)} proposals saved to {d / 'proposals.json'} (nothing changed on YouTube)")
    return 0


def cmd_apply(a: argparse.Namespace) -> int:
    d = _dir(a.channel)
    props = json.loads((d / "proposals.json").read_text(encoding="utf-8"))[: a.max]
    inv = {v["id"]: v for v in json.loads((d / "inventory.json").read_text(encoding="utf-8"))}
    if not a.yes:
        print(f"dry run: would update {len(props)} titles ({len(props) * 50} quota units). Re-run with --yes.")
        return 0
    yt = _service(a.channel)
    ok = 0
    with (d / "originals.jsonl").open("a", encoding="utf-8") as bak:
        for p in props:
            v = inv[p["id"]]
            bak.write(json.dumps({"id": v["id"], "title": v["title"], "new_title": p["new_title"],
                                  "at": time.strftime("%Y-%m-%dT%H:%M:%S")}, ensure_ascii=False) + "\n")
            bak.flush()
            snippet = {"title": p["new_title"], "description": v["description"], "tags": v["tags"],
                       "categoryId": v["categoryId"]}
            for k in ("defaultLanguage", "defaultAudioLanguage"):
                if v.get(k):
                    snippet[k] = v[k]
            try:
                yt.videos().update(part="snippet", body={"id": v["id"], "snippet": snippet}).execute()
                ok += 1
                print(f"updated {v['id']}: {p['new_title']}")
            except Exception as exc:  # quota or API error: stop cleanly, originals already saved
                print(f"stopped at {v['id']}: {exc}")
                break
    print(f"{ok}/{len(props)} updated")
    return 0


def cmd_revert(a: argparse.Namespace) -> int:
    d = _dir(a.channel)
    rows = [json.loads(l) for l in (d / "originals.jsonl").read_text().splitlines() if l.strip()]
    inv = {v["id"]: v for v in json.loads((d / "inventory.json").read_text(encoding="utf-8"))}
    if a.ids:
        rows = [r for r in rows if r["id"] in set(a.ids)]
    if not a.yes:
        print(f"dry run: would restore {len(rows)} original titles. Re-run with --yes.")
        return 0
    yt = _service(a.channel)
    for r in rows:
        v = inv[r["id"]]
        snippet = {"title": r["title"], "description": v["description"], "tags": v["tags"], "categoryId": v["categoryId"]}
        yt.videos().update(part="snippet", body={"id": r["id"], "snippet": snippet}).execute()
        print(f"restored {r['id']}: {r['title']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("inventory", "propose", "apply", "revert"):
        sp = sub.add_parser(name)
        sp.add_argument("--channel", required=True, choices=sorted(CHANNELS))
        if name == "propose":
            sp.add_argument("--limit", type=int, default=12)
            sp.add_argument("--spread", action="store_true", help="sample across the worst title groups")
            sp.add_argument("--only-repeated", action="store_true")
            sp.add_argument("--format", choices=["all", "short", "long"], default="all")
            sp.add_argument("--before", default="", help="only videos published before this ISO date")
        if name in ("apply", "revert"):
            sp.add_argument("--yes", action="store_true", help="actually write to YouTube")
        if name == "apply":
            sp.add_argument("--max", type=int, default=100)
        if name == "revert":
            sp.add_argument("--ids", nargs="*")
    a = ap.parse_args()
    return {"inventory": cmd_inventory, "propose": cmd_propose, "apply": cmd_apply, "revert": cmd_revert}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
