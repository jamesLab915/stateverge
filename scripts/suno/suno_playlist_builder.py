#!/usr/bin/env python3
"""
Create Suno Library playlists grouped by StateVerge music style/category.

Uses the logged-in Suno browser profile, fetches all clips via studio API,
classifies by prompt/style keywords from suno_prompts.json, then creates one
playlist per category and bulk-adds matching songs.

Examples:
  python3 suno_playlist_builder.py --dry-run
  python3 suno_playlist_builder.py --only-category rnb sleep spa
  python3 suno_playlist_builder.py --replace-existing
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright

from suno_api_client import SunoApiClient
from suno_workspace import dismiss_restore_dialog

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"
PROMPTS_FILE = Path(__file__).parent / "suno_prompts.json"
LIBRARY_ROOT = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
LOG_DIR = Path(__file__).parent / "logs"
DEFAULT_PREFIX = "SV · "

DISPLAY_NAMES = {
    "night_drive": "Night Drive NYC",
    "rainy_drive": "Rainy Drive",
    "calm_piano": "Calm Piano",
    "west_coast_drive": "West Coast Drive",
    "blues_city": "Blues City",
    "midnight_manhattan": "Midnight Manhattan",
    "evening_drive": "Evening Drive",
    "skyline_ambient": "Skyline Ambient",
    "rainy_night": "Rainy Night",
    "ferry_sunset": "Ferry Sunset",
    "rnb": "R&B Groove",
    "sleep": "Deep Sleep",
    "spa": "Spa Zen",
    "worship_hymns": "Worship Hymns",
    "chinese_female": "Chinese Female Pop",
    "chinese_male": "Chinese Male Pop",
    "worship_leader_atmosphere": "Worship Leader Piano",
    "neo_soul_chill_rnb_diverse": "Neo Soul Chill R&B",
    "public_domain_classic": "Public Domain Classics",
}

EXTRA_CATEGORIES = [
    {
        "category": "chinese_male",
        "title": "Chinese Male Pop",
        "style": "C-pop, Mandarin Chinese, male vocal, modern pop",
        "prompt": "modern Mandarin Chinese pop song, male vocalist, emotional C-pop, Chinese lyrics",
        "phrases": ["male vocal", "mandarin chinese", "chinese lyrics", "c-pop"],
    },
    {
        "category": "public_domain_classic",
        "title": "Public Domain Classics",
        "style": "jazz, public domain, instrumental cover",
        "prompt": "StateVerge Music Public Domain Classic, AI reimagined cover of public domain composition",
        "phrases": ["public domain classic", "stateverge music public domain classic"],
    },
]

STOPWORDS = {
    "a", "an", "the", "and", "or", "for", "with", "no", "only", "instrumental",
    "music", "song", "songs", "bpm", "background", "ambient", "cinematic",
    "soft", "gentle", "warm", "slow", "calm", "mood", "feel", "vibe", "at",
    "in", "on", "of", "to", "from", "by", "is", "are", "be", "but", "not",
}


def log(msg: str, indent: int = 0) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {'  ' * indent}{msg}", flush=True)


def clear_locks() -> None:
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)


def tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) >= 3 and w not in STOPWORDS}


def phrase_hits(text: str, phrases: list[str]) -> int:
    low = (text or "").lower()
    return sum(1 for p in phrases if p.lower() in low)


def load_category_profiles(prompts_path: Path) -> list[dict]:
    raw = json.loads(prompts_path.read_text(encoding="utf-8"))
    profiles: list[dict] = []
    for entry in raw:
        if "category" not in entry:
            continue
        cat = str(entry["category"])
        phrases = [cat.replace("_", " ")]
        if entry.get("title"):
            phrases.append(str(entry["title"]))
        for field in ("style", "prompt"):
            val = entry.get(field)
            if isinstance(val, str) and val.strip():
                phrases.append(val.strip())
        for variant in entry.get("prompt_variants") or []:
            if isinstance(variant, str):
                phrases.append(variant)
            elif isinstance(variant, dict):
                for key in ("prompt", "style", "title"):
                    if variant.get(key):
                        phrases.append(str(variant[key]))
        tokens: set[str] = set()
        for phrase in phrases:
            tokens |= tokenize(phrase)
        profiles.append(
            {
                "category": cat,
                "title": entry.get("title") or cat.replace("_", " ").title(),
                "phrases": phrases,
                "tokens": tokens,
                "instrumental_bias": bool(entry.get("no_vocals", False)),
            }
        )

    for extra in EXTRA_CATEGORIES:
        phrases = list(extra.get("phrases") or [])
        for field in ("style", "prompt", "title"):
            if extra.get(field):
                phrases.append(str(extra[field]))
        tokens: set[str] = set()
        for phrase in phrases:
            tokens |= tokenize(phrase)
        profiles.append(
            {
                "category": extra["category"],
                "title": extra.get("title") or extra["category"],
                "phrases": phrases,
                "tokens": tokens,
                "instrumental_bias": extra.get("no_vocals", False),
            }
        )
    return profiles


def clip_text(clip: dict) -> str:
    meta = clip.get("metadata") or {}
    parts = [
        clip.get("title") or "",
        meta.get("tags") or "",
        meta.get("gpt_description_prompt") or "",
        meta.get("prompt") or "",
    ]
    return " ".join(parts)


def rule_category(text: str) -> str | None:
    low = text.lower()
    if "stateverge music public domain classic" in low or "public domain classic" in low:
        return "public_domain_classic"
    if ("female vocal" in low or "female vocalist" in low or "breathy female" in low) and (
        "mandarin" in low or "chinese" in low or "c-pop" in low
    ):
        return "chinese_female"
    if ("male vocal" in low or "male vocalist" in low) and ("mandarin" in low or "chinese" in low or "c-pop" in low):
        if "female vocal" not in low and "female vocalist" not in low:
            return "chinese_male"
    if any(
        k in low
        for k in (
            "deep sleep music",
            "sleep music",
            "pure relaxation drift",
            "pure drift",
            "binaural undertone",
        )
    ):
        return "sleep"
    if any(
        k in low
        for k in (
            "luxury spa ambience",
            "spa ambience",
            "singing bowl",
            "japanese garden atmosphere",
            "spa zen",
        )
    ):
        return "spa"
    if "worship leader atmosphere" in low or "quiet worship leader" in low:
        return "worship_leader_atmosphere"
    if "neo soul smooth r&b instrumental" in low or "neo soul chill r&b" in low:
        return "neo_soul_chill_rnb_diverse"
    if any(k in low for k in ("smooth r&b groove", "warm rhodes electric piano, subtle finger-snaps")):
        return "rnb"
    if "peaceful worship hymn with soft piano, warm church organ, gentle choir" in low:
        return "worship_hymns"
    if "dark city night drive" in low or "night drive nyc" in low:
        return "night_drive"
    if "rainy drive" in low or "rainy city driving" in low:
        return "rainy_drive"
    if "calm solo piano" in low or "calm piano" in low:
        return "calm_piano"
    if "west coast drive" in low or "california coastal drive" in low:
        return "west_coast_drive"
    if "blues city" in low or "late night urban blues" in low:
        return "blues_city"
    if "midnight manhattan" in low:
        return "midnight_manhattan"
    if "evening drive" in low or "golden hour evening drive" in low:
        return "evening_drive"
    if "skyline ambient" in low or "city skyline panorama" in low:
        return "skyline_ambient"
    if "rainy night city" in low:
        return "rainy_night"
    if "ferry ride at sunset" in low or "ferry sunset" in low:
        return "ferry_sunset"
    return None


def score_clip_for_profile(clip: dict, profile: dict) -> float:
    text = clip_text(clip)
    low = text.lower()
    score = 0.0

    score += phrase_hits(low, profile.get("phrases") or []) * 8.0

    clip_tokens = tokenize(text)
    overlap = clip_tokens & (profile.get("tokens") or set())
    score += len(overlap) * 1.5

    cat = profile["category"]
    if cat == "public_domain_classic" and "public domain classic" in low:
        score += 25
    if cat == "chinese_female" and any(k in low for k in ("female vocal", "mandarin chinese", "c-pop")):
        score += 8
    if cat == "chinese_male" and any(k in low for k in ("male vocal", "mandarin chinese", "c-pop")):
        score += 8
        if "female vocal" in low:
            score -= 6
    if cat == "sleep" and any(k in low for k in ("deep sleep", "sleep music", "binaural", "pure drift")):
        score += 10
    if cat == "spa" and any(k in low for k in ("spa ambience", "singing bowl", "koto", "japanese garden")):
        score += 10
    if cat == "rnb" and any(k in low for k in ("smooth r&b", "neo soul", "rhodes")):
        score += 6
    if cat == "neo_soul_chill_rnb_diverse" and "neo soul" in low and "instrumental" in low:
        score += 8
    if cat == "worship_leader_atmosphere" and "worship leader" in low and "instrumental only" in low:
        score += 12
    elif cat == "worship_leader_atmosphere":
        score -= 8
    if cat == "worship_hymns" and "worship hymn" in low and "choir" in low:
        score += 8

    meta = clip.get("metadata") or {}
    prompt = (meta.get("prompt") or "").strip()
    if profile.get("instrumental_bias") and prompt == "[Instrumental]":
        score += 1.0

    return score


def classify_clips(
    clips: list[dict],
    profiles: list[dict],
    *,
    min_score: float,
) -> tuple[dict[str, list[dict]], list[dict]]:
    by_cat: dict[str, list[dict]] = defaultdict(list)
    unassigned: list[dict] = []

    for clip in clips:
        text = clip_text(clip)
        ruled = rule_category(text)
        if ruled:
            by_cat[ruled].append(clip)
            continue

        ranked = sorted(
            ((score_clip_for_profile(clip, p), p["category"]) for p in profiles),
            reverse=True,
        )
        best_score, best_cat = ranked[0]
        second_score = ranked[1][0] if len(ranked) > 1 else 0.0
        if best_score < min_score:
            unassigned.append(clip)
            continue
        if best_score < min_score + 4 and (best_score - second_score) < 2.0:
            unassigned.append(clip)
            continue
        by_cat[best_cat].append(clip)
    return by_cat, unassigned


def playlist_name(prefix: str, profile: dict, *, part: int | None = None) -> str:
    label = DISPLAY_NAMES.get(profile["category"]) or profile.get("title") or profile["category"]
    name = f"{prefix}{label}"
    if part and part > 1:
        name = f"{name} ({part})"
    return name


def chunked(items: list[str], size: int) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def is_managed_playlist_name(name: str, prefix: str) -> bool:
    n = (name or "").strip()
    if not n:
        return False
    if n.lower() == "untitled":
        return True
    p = prefix.strip()
    if n.startswith(prefix) or n.startswith(p.replace(" ", "")):
        return True
    if n.startswith("SV"):
        return True
    return False


def trash_managed_playlists(client: SunoApiClient, prefix: str) -> list[str]:
    trashed: list[str] = []
    for pl in client.list_all_playlists():
        name = pl.get("name") or ""
        if not is_managed_playlist_name(name, prefix):
            continue
        client.trash_playlist(pl["id"])
        trashed.append(name)
        time.sleep(0.12)
    return trashed


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Suno playlists per StateVerge style")
    ap.add_argument("--prompts", type=Path, default=PROMPTS_FILE)
    ap.add_argument("--prefix", default=DEFAULT_PREFIX, help="Playlist name prefix")
    ap.add_argument("--min-score", type=float, default=6.0, help="Minimum match score")
    ap.add_argument("--batch-size", type=int, default=40, help="Clips per API add call")
    ap.add_argument(
        "--max-per-playlist",
        type=int,
        default=200,
        help="Max songs per playlist (Suno limit); overflow splits into (2), (3)…",
    )
    ap.add_argument("--only-category", nargs="*", help="Limit to these categories")
    ap.add_argument("--dry-run", action="store_true", help="Classify only, do not create playlists")
    ap.add_argument(
        "--replace-existing",
        action="store_true",
        help="Reuse existing playlists with the same prefixed name (add missing clips only)",
    )
    ap.add_argument("--headless", action="store_true")
    ap.add_argument(
        "--fix-all",
        action="store_true",
        help="Trash all existing SV/测试播放列表，再按风格完整重建",
    )
    args = ap.parse_args()

    if args.fix_all:
        args.replace_existing = True

    profiles = load_category_profiles(args.prompts)
    active_profiles = profiles
    if args.only_category:
        wanted = set(args.only_category)
        active_profiles = [p for p in profiles if p["category"] in wanted]
        if not active_profiles:
            log(f"未找到分类: {', '.join(args.only_category)}")
            return 1

    clear_locks()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = LOG_DIR / f"suno_playlist_build_{stamp}.json"

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=args.headless,
            viewport={"width": 1680, "height": 1000},
        )
        page = ctx.new_page()
        dismiss_restore_dialog(page)
        client = SunoApiClient(page, ctx.request)
        log("连接 Suno API …")
        client.bootstrap()
        log(f"用户 ID: {client.user_id}")

        if args.fix_all:
            log("清理旧播放列表（SV / 测试 / 命名错误）…")
            removed = trash_managed_playlists(client, args.prefix)
            log(f"已移入回收站 {len(removed)} 个播放列表", indent=1)
            for name in sorted(removed):
                log(f"  - {name}", indent=1)

        log("拉取全部歌曲 …")
        clips = client.fetch_all_clips()
        log(f"共 {len(clips)} 首")

        by_cat, unassigned = classify_clips(clips, profiles, min_score=args.min_score)
        log("分类结果：")
        for profile in active_profiles:
            cat = profile["category"]
            n = len(by_cat.get(cat, []))
            local_n = 0
            local_dir = LIBRARY_ROOT / cat
            if local_dir.is_dir():
                local_n = sum(1 for f in local_dir.iterdir() if f.suffix.lower() in {".mp3", ".wav", ".m4a"})
            log(f"  {cat:<28} {n:>4} 首  (本地文件夹 {local_n:>3})", indent=1)
        log(f"  {'[未匹配]':<28} {len(unassigned):>4} 首", indent=1)

        report = {
            "generated_at": datetime.now().isoformat(),
            "total_clips": len(clips),
            "prefix": args.prefix,
            "categories": {},
            "unassigned_count": len(unassigned),
        }
        for profile in active_profiles:
            cat = profile["category"]
            items = by_cat.get(cat, [])
            report["categories"][cat] = {
                "playlist_name": playlist_name(args.prefix, profile),
                "count": len(items),
                "sample_titles": [c.get("title") for c in items[:8]],
            }

        if args.dry_run:
            report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
            log(f"dry-run 报告: {report_path}")
            ctx.close()
            return 0

        existing = {pl.get("name"): pl for pl in client.list_playlists()}
        created = 0
        added_total = 0

        for profile in active_profiles:
            cat = profile["category"]
            clip_ids = [c["id"] for c in by_cat.get(cat, []) if c.get("id")]
            if not clip_ids:
                log(f"跳过 [{cat}] — 0 首匹配")
                continue

            chunks = chunked(clip_ids, max(1, args.max_per_playlist))
            for part_idx, part_ids in enumerate(chunks, start=1):
                part = part_idx if len(chunks) > 1 else None
                name = playlist_name(args.prefix, profile, part=part)
                pl = existing.get(name)
                if pl and args.replace_existing:
                    playlist_id = pl["id"]
                    log(f"复用播放列表 [{name}] ({len(part_ids)} 首待加入)")
                elif pl and not args.replace_existing:
                    log(f"跳过 [{name}] — 已存在（加 --replace-existing 可追加）")
                    continue
                else:
                    pl = client.create_playlist(name)
                    playlist_id = pl["id"]
                    existing[name] = pl
                    created += 1
                    log(f"创建播放列表 [{name}]")

                already = {
                    row.get("clip", {}).get("id")
                    for row in (client.get_playlist(playlist_id).get("playlist_clips") or [])
                }
                todo = [cid for cid in part_ids if cid not in already]
                for batch in chunked(todo, max(1, args.batch_size)):
                    try:
                        client.add_clips(playlist_id, batch)
                    except RuntimeError as exc:
                        if "length limit" in str(exc).lower() and len(batch) > 1:
                            for single in batch:
                                client.add_clips(playlist_id, [single])
                        else:
                            raise
                    added_total += len(batch)
                    time.sleep(0.2)
                log(
                    f"  ✅ [{cat}] {name}: 新增 {len(todo)} 首（播放列表共约 {len(already) + len(todo)} 首）",
                    indent=1,
                )

        report["created_playlists"] = created
        report["clips_added"] = added_total
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        log(f"完成。新建 {created} 个播放列表，追加 {added_total} 首。报告: {report_path}")
        ctx.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
