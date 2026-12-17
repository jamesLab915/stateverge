"""Holiday-album orchestrator CLI.

Examples:
  python -m agents.holiday_albums.cli list
  python -m agents.holiday_albums.cli plan --holiday christmas
  python -m agents.holiday_albums.cli packets --holiday christmas
  python -m agents.holiday_albums.cli metadata --all
  python -m agents.holiday_albums.cli image-prompts --holiday christmas
  python -m agents.holiday_albums.cli thumbnails --holiday christmas
  python -m agents.holiday_albums.cli assemble --holiday christmas --variant A --sample-sec 45
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from agents.holiday_albums import packaging, render
from agents.holiday_albums.spec import REPO, Variant, load_config


def _data_dir(cfg, variant: Variant) -> Path:
    root = REPO / str(cfg.defaults.get("data_root") or "data/holiday_albums")
    d = root / variant.holiday_key
    d.mkdir(parents=True, exist_ok=True)
    return d


def _media_dir(cfg, variant: Variant) -> Path:
    root = Path(str(cfg.defaults.get("output_root") or "/Volumes/SV_CACHE/renders/stateverge_holiday_mvs_v1"))
    d = root / variant.holiday_key / variant.slug
    return d


def _images_dir(cfg, holiday_key: str) -> Path:
    root = Path(str(cfg.defaults.get("output_root") or "/Volumes/SV_CACHE/renders/stateverge_holiday_mvs_v1"))
    return root / holiday_key / "_images"


def _select(cfg, args) -> list[Variant]:
    if getattr(args, "all", False) or not getattr(args, "holiday", None):
        return cfg.all_variants(getattr(args, "holiday", None))
    if getattr(args, "variant", None):
        return [cfg.get_variant(args.holiday, args.variant)]
    return cfg.all_variants(args.holiday)


def cmd_list(cfg, args) -> int:
    for v in cfg.all_variants():
        print(f"{v.holiday_key:10s} {v.variant_key}  {v.name:22s} | {v.thumbnail_title}")
    return 0


def cmd_plan(cfg, args) -> int:
    plan = cfg.plan_songs(overrides={"target_duration_sec": args.target_sec} if args.target_sec else None)
    ferry = render.list_media(Path(str(cfg.defaults.get("footage_pool"))), render.VIDEO_EXTS)
    print(f"Song plan: {json.dumps(plan.to_dict(), ensure_ascii=False)}")
    print(f"Ferry clips available: {len(ferry)}")
    for v in _select(cfg, args):
        images = render.list_media(_images_dir(cfg, v.holiday_key), render.IMAGE_EXTS)
        segs = render.build_timeline(
            ferry=ferry, images=images, target_sec=plan.target_duration_sec,
            ferry_ratio=float(cfg.defaults["mix"]["ferry_ratio"]),
            image_seg_sec=float(cfg.defaults["mix"]["image_segment_sec"]),
        )
        print(f"\n{v.display}")
        print(f"  unique songs to generate: {plan.unique_songs} (~{plan.avg_song_sec}s each)")
        print(f"  images in pool: {len(images)}")
        print(f"  timeline: {json.dumps(render.timeline_summary(segs), ensure_ascii=False)}")
    return 0


def cmd_packets(cfg, args) -> int:
    plan = cfg.plan_songs(overrides={"target_duration_sec": args.target_sec} if args.target_sec else None)
    for v in _select(cfg, args):
        packet = packaging.build_suno_packet(v, plan)
        out = _data_dir(cfg, v) / f"{v.slug}.suno.json"
        out.write_text(json.dumps(packet, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Suno packet ({len(packet['songs'])} songs) -> {out}")
    return 0


def cmd_metadata(cfg, args) -> int:
    for v in _select(cfg, args):
        meta = packaging.youtube_metadata(v, cfg)
        out = _data_dir(cfg, v) / f"{v.slug}.youtube.json"
        out.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"YouTube metadata -> {out}")
    return 0


def cmd_suno_prompts(cfg, args) -> int:
    """Export holiday packets into suno_batch_auto.py prompt files (per holiday)."""
    plan = cfg.plan_songs(overrides={"target_duration_sec": args.target_sec} if args.target_sec else None)
    selected = _select(cfg, args)
    by_holiday: dict[str, list] = {}
    for v in selected:
        by_holiday.setdefault(v.holiday_key, []).append(v)
    for hk, variants in by_holiday.items():
        entries = [packaging.build_batch_entry(v, plan) for v in variants]
        out = _data_dir(cfg, variants[0]) / f"{hk}_suno_prompts.json"
        out.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        cats = ", ".join(e["category"] for e in entries)
        print(f"Suno batch prompts ({len(entries)} categories x {plan.unique_songs} target) -> {out}")
        print(f"  categories: {cats}")
    return 0


def cmd_image_prompts(cfg, args) -> int:
    out_all: dict[str, Any] = {}
    keys = [args.holiday] if getattr(args, "holiday", None) and not getattr(args, "all", False) else cfg.holiday_keys()
    for hk in keys:
        h = cfg.raw["holidays"][hk]
        kws = list(h.get("image_keywords") or [])
        out_all[hk] = kws
        print(f"\n# {h.get('label', hk)}  (pool: {_images_dir(cfg, hk)})")
        for i, kw in enumerate(kws, 1):
            print(f"  {hk}_{i:02d}: {kw}")
    return 0


def cmd_thumbnails(cfg, args) -> int:
    ferry = render.list_media(Path(str(cfg.defaults.get("footage_pool"))), render.VIDEO_EXTS)
    for v in _select(cfg, args):
        images = render.list_media(_images_dir(cfg, v.holiday_key), render.IMAGE_EXTS)
        vidx = max(0, ord(v.variant_key.upper()) - ord("A"))
        source = images[vidx % len(images)] if images else (ferry[0] if ferry else None)
        if source is None:
            print(f"SKIP {v.slug}: no image or ferry source")
            continue
        mdir = _media_dir(cfg, v)
        mdir.mkdir(parents=True, exist_ok=True)
        out = mdir / f"{v.slug}_thumb.jpg"
        res = render.render_thumbnail(
            source=source, title=v.thumbnail_title, subtitle=v.thumbnail_subtitle,
            out=out, size=str(cfg.defaults.get("thumbnail_size", "1280x720")),
            font=str(cfg.defaults.get("font_path") or ""),
            twinkle_opts=cfg.defaults.get("twinkle"),
        )
        print(f"{'OK ' if res['ok'] else 'ERR'} thumbnail -> {out}  src={source.name}")
        if not res["ok"]:
            print("   " + res.get("stderr_tail", ""))
    return 0


def cmd_assemble(cfg, args) -> int:
    v = cfg.get_variant(args.holiday, args.variant)
    plan = cfg.plan_songs(overrides={"target_duration_sec": args.target_sec} if args.target_sec else None)
    target = float(args.sample_sec) if args.sample_sec else float(plan.target_duration_sec)
    w, h = (int(x) for x in str(cfg.defaults.get("resolution", "1920x1080")).split("x"))
    fps = int(cfg.defaults.get("fps", 30))
    ferry = render.list_media(Path(str(cfg.defaults.get("footage_pool"))), render.VIDEO_EXTS)
    images = render.list_media(_images_dir(cfg, v.holiday_key), render.IMAGE_EXTS)
    if not ferry and not images:
        print("ERROR: no ferry footage or images available")
        return 2
    segs = render.build_timeline(
        ferry=ferry, images=images, target_sec=target,
        ferry_ratio=float(cfg.defaults["mix"]["ferry_ratio"]),
        image_seg_sec=float(cfg.defaults["mix"]["image_segment_sec"]),
    )
    print(f"timeline: {json.dumps(render.timeline_summary(segs), ensure_ascii=False)}")
    mdir = _media_dir(cfg, v)
    work = mdir / "work"
    work.mkdir(parents=True, exist_ok=True)
    encoder = str(cfg.defaults.get("video_encoder") or "libx264")
    bitrate = str(cfg.defaults.get("video_bitrate") or "12M")
    hwaccel = str(cfg.defaults.get("hwaccel") or "")
    tw = cfg.defaults.get("twinkle") or {}
    visual = work / "visual.mp4"
    r1 = render.assemble_visual(segs, visual, work, w=w, h=h, fps=fps,
                                ken_burns=bool(cfg.defaults["mix"].get("ken_burns", False)),
                                encoder=encoder, bitrate=bitrate, hwaccel=hwaccel,
                                twinkle_opts=tw, blend=str(tw.get("blend", "screen")))
    print(f"visual: {json.dumps({k: r1[k] for k in r1 if k != 'stderr_tail'}, ensure_ascii=False)}")
    if not r1["ok"]:
        print(r1.get("stderr_tail", ""))
        return 3
    final_visual = visual
    audio: Path | None = None
    songs_dir = Path(args.songs_dir) if args.songs_dir else None
    if songs_dir and songs_dir.is_dir():
        songs = render.list_media(songs_dir, render.AUDIO_EXTS)
        if songs:
            audio_out = work / "audio_bed.m4a"
            ra = render.build_audio_bed(songs, audio_out, target_sec=target,
                                        loudnorm=str(cfg.defaults.get("audio_loudnorm")),
                                        crossfade_sec=float(cfg.defaults.get("crossfade_sec", 4)))
            print(f"audio: {json.dumps({k: ra[k] for k in ra if k != 'stderr_tail'}, ensure_ascii=False)}")
            if ra["ok"]:
                audio = audio_out
    out = mdir / f"{v.slug}{'_sample' if args.sample_sec else ''}.mp4"
    rm = render.mux(final_visual, audio, out)
    print(f"{'OK ' if rm['ok'] else 'ERR'} MV -> {out}")
    if not rm["ok"]:
        print(rm.get("stderr_tail", ""))
        return 4
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="StateVerge holiday-album orchestrator")
    ap.add_argument("--config", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_common(p, *, with_variant=False, with_assemble=False):
        p.add_argument("--holiday")
        p.add_argument("--all", action="store_true")
        p.add_argument("--target-sec", type=int, default=0)
        if with_variant:
            p.add_argument("--variant")
        if with_assemble:
            p.add_argument("--variant", required=True)
            p.add_argument("--sample-sec", type=int, default=0)
            p.add_argument("--songs-dir", default=None)

    add_common(sub.add_parser("list"))
    add_common(sub.add_parser("plan"), with_variant=True)
    add_common(sub.add_parser("packets"), with_variant=True)
    add_common(sub.add_parser("metadata"), with_variant=True)
    add_common(sub.add_parser("suno-prompts"), with_variant=True)
    add_common(sub.add_parser("image-prompts"))
    add_common(sub.add_parser("thumbnails"), with_variant=True)
    add_common(sub.add_parser("assemble"), with_assemble=True)

    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    dispatch = {
        "list": cmd_list, "plan": cmd_plan, "packets": cmd_packets,
        "metadata": cmd_metadata, "suno-prompts": cmd_suno_prompts,
        "image-prompts": cmd_image_prompts,
        "thumbnails": cmd_thumbnails, "assemble": cmd_assemble,
    }
    return dispatch[args.cmd](cfg, args)


if __name__ == "__main__":
    sys.exit(main())
