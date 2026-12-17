"""Monthly music production — YouTube research → Suno catalogs → MV dispatch."""

from __future__ import annotations

import json
import random
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import CODE_ROOT
from agents.trend_drive.brief_generator import NICHE_BRIEF_SPECS
from agents.trend_drive.music_research_orchestrator import dispatch_channel
from agents.trend_drive.paths import ensure_trend_drive_dirs, trend_drive_paths
from agents.trend_drive.song_catalog import generate_catalog, write_catalog, write_catalog_suno_prompts
from agents.trend_drive.suno_budget import append_ledger, budget_snapshot, load_budget, plan_channel_submits
from agents.trend_drive.youtube_research import run_research

# Vocal Suno submits require unique lyrics (scripts/suno/lyrics_differentiation.py).
import sys

_LYRICS_DIR = CODE_ROOT / "scripts" / "suno"
if str(_LYRICS_DIR) not in sys.path:
    sys.path.insert(0, str(_LYRICS_DIR))
from lyrics_differentiation import build_unique_lyrics


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (s or "x").lower()).strip("_")[:40]


def _load_channel_brief(ch_id: str, niche: str) -> dict[str, Any] | None:
    paths = trend_drive_paths()
    p = paths["research"] / "channel_briefs" / ch_id / f"{niche}.json"
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    spec = NICHE_BRIEF_SPECS.get(niche)
    if spec:
        return {**spec, "primary_channel": ch_id}
    return None


def _vocal_track_variants(
    brief: dict[str, Any],
    *,
    count: int,
    seed: int,
    category: str,
    channel_id: str,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    base_style = str(brief.get("suno_style") or "")
    base_prompt = str(brief.get("suno_prompt") or "")
    genre = str(brief.get("genre") or brief.get("id") or "track")
    no_vocals = bool(brief.get("no_vocals", False))

    en_themes = ["quiet hope", "rest for the weary", "calm in the storm", "gentle prayer", "new morning"]
    zh_scenes = ["雨夜窗边", "深夜开车", "城市霓虹", "思乡路上", "码头晚风", "地铁出口"]
    sleep_textures = ["soft rain on glass", "distant ocean swell", "felt piano decay", "midnight hush"]

    tracks: list[dict[str, Any]] = []
    used_titles: set[str] = set()
    for i in range(count):
        slot = i + 1
        if channel_id == "stateverge_music_zh":
            scene = rng.choice(zh_scenes)
            title = f"{'夜雨' if '雨' in scene else '深夜'}{['低语', '回声', '航线', '独白', '慢歌'][i % 5]}{slot:02d}"
            prompt = f"{base_prompt}, 场景:{scene}, 原创华语情歌, slot {slot}"
            style = f"{base_style}, {scene}, 72 BPM"
        elif channel_id == "stateverge_sleep":
            tex = rng.choice(sleep_textures)
            title = f"Sleep {tex.split()[0].title()} {slot:02d}"
            prompt = f"{base_prompt}, {tex}, ultra soft dynamics, no percussion spikes, slot {slot}"
            style = f"{base_style}, {tex}, 50 BPM"
        elif no_vocals:
            title = f"{genre.split()[0].title()} Drift {slot:02d}"
            prompt = f"{base_prompt}, variation {slot}, unique hook placement"
            style = base_style
        else:
            theme = rng.choice(en_themes)
            title = f"{theme.title().replace(' ', '')} Song {slot:02d}"
            prompt = f"{base_prompt}, theme: {theme}, unique melody phrase, slot {slot}"
            style = f"{base_style}, {theme}"

        title = title[:48]
        while title.lower() in used_titles:
            title = f"{title[:40]}{slot}"
        used_titles.add(title.lower())

        track_id = f"{category}_{slot:03d}"
        tracks.append(
            {
                "slot": slot,
                "track_id": track_id,
                "song_title": title,
                "suno_title": title,
                "suno_style": style,
                "suno_prompt": prompt,
                "youtube_title": title,
                "no_vocals": no_vocals,
            }
        )
    return tracks


def _catalog_from_brief(
    brief: dict[str, Any],
    *,
    channel_id: str,
    category: str,
    count: int,
    seed: int,
) -> dict[str, Any]:
    tracks = _vocal_track_variants(
        brief, count=count, seed=seed, category=category, channel_id=channel_id
    )
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return {
        "version": "channel_suno_catalog_v1",
        "catalog_id": f"{category}_{count}_{ts}",
        "brief_id": brief.get("id") or category,
        "category": category,
        "output_category": category,
        "primary_channel": channel_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(tracks),
        "tracks": tracks,
    }


def _write_channel_suno_prompts(catalog: dict[str, Any], *, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    ch = catalog.get("primary_channel") or "channel"
    brief_id = catalog.get("brief_id") or catalog.get("category")
    out = out_dir / f"suno_{_slug(ch)}_{_slug(str(brief_id))}.json"

    variants = []
    for i, tr in enumerate(catalog.get("tracks") or []):
        slot = int(tr.get("slot") or (i + 1))
        no_vocals = bool(tr.get("no_vocals", True))
        variant: dict[str, Any] = {
            "prompt": tr.get("suno_prompt"),
            "style": tr.get("suno_style"),
            "title": tr.get("suno_title") or tr.get("song_title"),
            "track_id": tr.get("track_id"),
            "song_title": tr.get("song_title"),
        }
        if not no_vocals:
            verses = [
                str(tr.get("suno_prompt") or "")[:120],
                f"Verse for {tr.get('song_title') or slot}",
                f"Bridge line {slot}",
            ]
            variant["lyrics"] = build_unique_lyrics(verses, slot - 1)
        variants.append(variant)
    first = catalog.get("tracks", [{}])[0]
    entry = {
        "category": catalog.get("output_category") or catalog.get("category"),
        "style": first.get("suno_style", ""),
        "prompt": first.get("suno_prompt", ""),
        "title": first.get("song_title", ""),
        "prompt_variants": variants,
        "no_vocals": bool(first.get("no_vocals", True)),
        "skip_lyrics_check": bool(first.get("no_vocals", True)),
        "model": load_budget().get("model_default") or "chirp-fenix",
        "target": len(variants),
        "n_songs": 1,
        "wait_sec": 130,
        "primary_channel": catalog.get("primary_channel"),
        "channel_catalog_id": catalog.get("catalog_id"),
    }
    out.write_text(json.dumps([entry], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def run_monthly_production(
    *,
    refresh_research: bool = True,
    execute_suno: bool = False,
    render: bool = True,
    seed: int | None = None,
) -> dict[str, Any]:
    ensure_trend_drive_dirs()
    paths = trend_drive_paths()
    budget = load_budget()
    plan = plan_channel_submits(budget)
    seed = seed or int(datetime.now(timezone.utc).strftime("%Y%m%d"))
    month_dir = paths["research"] / "monthly_plans" / plan["month"]
    month_dir.mkdir(parents=True, exist_ok=True)
    prompts_dir = paths["prompts"] / f"monthly_{plan['month']}"
    prompts_dir.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "cycle": "monthly_music_production_v1",
        "month": plan["month"],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "budget": plan,
        "phases": {},
    }

    if refresh_research:
        research = run_research()
        from agents.trend_drive.brief_generator import apply_research_to_briefs

        manifest = apply_research_to_briefs(research)
        report["phases"]["research"] = {
            "report_id": research.get("report_id"),
            "executive_summary": research.get("executive_summary"),
            "briefs": manifest.get("channels_updated"),
        }

    catalogs: list[dict[str, Any]] = []
    suno_queues: list[str] = []
    ch_cfg = budget.get("channels") or {}

    for ch_id, ch_plan in plan["channels"].items():
        if ch_plan.get("submits", 0) <= 0:
            continue
        ch = ch_cfg.get(ch_id) or {}
        track_count = min(int(ch_plan["submits"]), int(ch.get("tracks_per_brief") or ch_plan["submits"]))

        if ch_id == "trend_drive_mv":
            brief_ids = ch.get("brief_ids") or []
            per_brief = max(3, track_count // max(1, len(brief_ids)))
            for brief_id in brief_ids:
                try:
                    cat = generate_catalog(brief_id, count=per_brief, seed=seed + hash(brief_id) % 10000)
                    cat["primary_channel"] = ch_id
                    cat_path = write_catalog(cat)
                    prompt_path = write_catalog_suno_prompts(
                        cat, out_path=prompts_dir / f"suno_trend_{brief_id}.json"
                    )
                    catalogs.append(
                        {"channel": ch_id, "brief_id": brief_id, "catalog": str(cat_path), "prompts": str(prompt_path)}
                    )
                    suno_queues.append(str(prompt_path))
                    append_ledger(
                        {
                            "action": "plan_catalog",
                            "channel": ch_id,
                            "brief_id": brief_id,
                            "tracks": per_brief,
                            "credits": per_brief * int(budget.get("credits_per_submit") or 10),
                        }
                    )
                except Exception as exc:  # noqa: BLE001
                    catalogs.append({"channel": ch_id, "brief_id": brief_id, "error": str(exc)})
        else:
            niche = str(ch.get("brief_niche") or "")
            brief = _load_channel_brief(ch_id, niche)
            if not brief:
                catalogs.append({"channel": ch_id, "error": f"no brief for {niche}"})
                continue
            category = str(ch.get("category") or niche)
            cat = _catalog_from_brief(
                brief, channel_id=ch_id, category=category, count=track_count, seed=seed + hash(ch_id) % 9999
            )
            cat_path = month_dir / f"catalog_{ch_id}_{niche}.json"
            cat_path.write_text(json.dumps(cat, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            prompt_path = _write_channel_suno_prompts(cat, out_dir=prompts_dir)
            catalogs.append(
                {"channel": ch_id, "catalog": str(cat_path), "prompts": str(prompt_path), "tracks": track_count}
            )
            suno_queues.append(str(prompt_path))
            append_ledger(
                {
                    "action": "plan_catalog",
                    "channel": ch_id,
                    "niche": niche,
                    "tracks": track_count,
                    "credits": track_count * int(budget.get("credits_per_submit") or 10),
                }
            )

    report["phases"]["catalogs"] = catalogs
    master_queue = prompts_dir / "monthly_suno_master_queue.json"
    master_queue.write_text(json.dumps({"queues": suno_queues, "month": plan["month"]}, indent=2) + "\n", encoding="utf-8")
    report["phases"]["suno_master_queue"] = str(master_queue)

    if execute_suno and suno_queues:
        suno_results = []
        suno_scripts = CODE_ROOT / "scripts" / "suno"
        if str(suno_scripts) not in sys.path:
            sys.path.insert(0, str(suno_scripts))
        from suno_env import apply_ui_defaults, suno_batch_cmd

        apply_ui_defaults()
        for q in suno_queues[:2]:
            cat_data = json.loads(Path(q).read_text(encoding="utf-8"))
            category = cat_data[0].get("category") if cat_data else None
            out_root = None
            for ch in ch_cfg.values():
                if ch.get("category") == category:
                    out_root = ch.get("output_suno_root")
                    break
            if not out_root and category and "trend_" in str(category):
                out_root = ch_cfg.get("trend_drive_mv", {}).get("output_suno_root")
            if not out_root:
                out_root = str(paths["suno"])
            cmd = suno_batch_cmd(
                prompts_file=Path(q),
                library_root=Path(out_root),
                repo_root=CODE_ROOT,
            )
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=14_400, check=False)
                suno_results.append(
                    {"queue": q, "returncode": proc.returncode, "mode": "ui", "stderr_tail": (proc.stderr or "")[-500:]}
                )
            except subprocess.TimeoutExpired:
                suno_results.append({"queue": q, "status": "timeout", "mode": "ui"})
        report["phases"]["suno_execution"] = suno_results

    if render:
        render_cfg = budget.get("render_after_suno") or {}
        renders: dict[str, Any] = {}
        for ch_id, limit in render_cfg.items():
            if int(limit) <= 0:
                continue
            renders[ch_id] = dispatch_channel(ch_id, render_limit=int(limit), force=True)
        report["phases"]["renders"] = renders

    report["budget_after"] = budget_snapshot()
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["status"] = "complete"

    out = month_dir / f"monthly_production_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    report["report_path"] = str(out)
    _write_monthly_md(report, plan)
    return report


def _write_monthly_md(report: dict[str, Any], plan: dict[str, Any]) -> Path:
    paths = trend_drive_paths()
    p = paths["research"] / "monthly_plans" / plan["month"] / "MONTHLY_PRODUCTION.md"
    lines = [
        f"# Monthly Music Production — {plan['month']}",
        "",
        f"**Credits:** {plan['monthly_credits']} | **Planned:** {plan['total_planned_credits']} | **Spent:** {plan.get('already_spent', 0)}",
        "",
        "## Channel plan",
    ]
    for ch_id, ch in plan.get("channels", {}).items():
        lines.append(f"- **{ch.get('label', ch_id)}:** {ch.get('submits')} submits ({ch.get('credits')} credits)")
    lines.extend(["", "## Catalogs", ""])
    for c in report.get("phases", {}).get("catalogs") or []:
        if c.get("error"):
            lines.append(f"- {c.get('channel')}: ERROR {c.get('error')}")
        else:
            lines.append(f"- {c.get('channel')}: `{c.get('prompts') or c.get('catalog')}`")
    lines.extend(["", "## Suno master queue", f"`{report.get('phases', {}).get('suno_master_queue')}`", ""])
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p
