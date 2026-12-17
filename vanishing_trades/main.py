#!/usr/bin/env python3
"""VanishingTrades 消失的行业 —— 全自动 YouTube 纪录片流水线入口。

用法见 README.md，或 `python main.py --help`。
"""

from __future__ import annotations

import argparse
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path

from config import settings
from pipeline import (
    step1_fetch,
    step2_upscale,
    step3_script,
    step4_tts,
    step5_compose,
    step6_metadata,
    step7_upload,
    step8_visual_polish,
)
from pipeline.catalog import (
    load_catalog_entries_sorted,
    load_story_entries_sorted,
    load_stories,
    load_trades,
)
from pipeline.db import Database, format_episode_table
from pipeline.deliver import bundle_episode
from pipeline import source_quality
from pipeline.log import get_logger
from pipeline.quality_gate import QualityGateError, run as run_quality_gate
from pipeline.review import (
    add_failed_review_item,
    add_to_review_queue,
    approve_review_item,
    find_approved_pending_publish,
    format_review_table,
    list_review_queue,
    mark_publish_failed,
    mark_published,
    reject_review_item,
)

log = get_logger("main")


def get_trades() -> dict[str, dict]:
    """优先 trades_catalog.json，不存在则 fallback 内置 5 个示例职业。"""
    return load_trades()


@dataclass
class EpisodeArgs:
    trade: str
    lang: str
    skip_upload: bool = False
    skip_upscale: bool = False
    force: bool = False
    generate_thumbnail: bool = False
    thumbnail_mode: str = "frame"
    ken_burns: bool = False
    upload_thumbnail: bool = False
    quality_gate: bool = True
    quality_gate_strict: bool = False
    skip_quality_gate: bool = False
    require_review: bool = True
    upload_privacy: str = "private"
    public_after_review: bool = False
    bundle_deliverable: bool = True
    tts_engine: str = "auto"
    content_mode: str = "trade"  # trade | history


@dataclass
class EpisodeResult:
    trade: str
    lang: str
    output_path: str | None = None
    thumbnail_path: str | None = None
    review_id: str | None = None
    youtube_video_id: str | None = None
    deliverable_path: str | None = None
    episode_status: str = "ready"  # ready | pending_review | approved | published


def _do_step(db: Database, episode_id: int, name: str, fn, *, force: bool):
    """执行单个步骤并写入 DB 状态；返回 fn() 的结果。"""
    if db.is_done(episode_id, name) and not force:
        log.info("步骤 [%s] 已完成，跳过", name)
        artifact = db.get_artifact(episode_id, name)
        return artifact
    db.set_step(episode_id, name, "running")
    try:
        result = fn()
        artifact = str(result) if isinstance(result, (str, Path)) else None
        db.set_step(episode_id, name, "done", artifact=artifact)
        return result
    except Exception as exc:  # noqa: BLE001 - 记录并向上抛
        fail_status = "failed" if name in ("visual_polish", "quality_gate") else "error"
        db.set_step(episode_id, name, fail_status, error=str(exc))
        log.error("步骤 [%s] 失败：%s", name, exc)
        raise


def resolve_topic(key: str, content_mode: str) -> tuple[str, dict, str]:
    """返回 (topic_key, topic_dict, effective_content_mode)。"""
    if content_mode == "history":
        stories = load_stories()
        if key not in stories:
            raise ValueError(
                f"未知历史选题 '{key}'。运行 `python main.py --stories` 查看列表。"
            )
        return key, stories[key], "history"
    trades = get_trades()
    if key not in trades:
        raise ValueError(
            f"未知职业 '{key}'。运行 `python main.py --trades` 查看可用 trade。"
        )
    return key, trades[key], "trade"


def run_episode(args: EpisodeArgs) -> EpisodeResult:
    """单集流水线（单语言 zh/en；batch 与 CLI 共用）。"""
    topic_key = args.trade
    lang = args.lang

    topic_key, topic, content_mode = resolve_topic(topic_key, args.content_mode)
    if lang not in ("zh", "en"):
        raise ValueError(f"lang 必须是 zh 或 en，收到：{lang}")

    db = Database()
    settings.ensure_dirs()

    mode_label = "历史往事" if content_mode == "history" else "消失职业"
    log.info("=== %s（%s / %s / %s）开始 ===", topic["name_zh"], topic_key, lang, mode_label)
    raw_clips = step1_fetch.run(
        topic_key,
        topic.get("ia_query"),
        archive_queries=topic.get("archive_queries"),
        keywords=topic.get("keywords"),
        force=args.force,
        strict_relevance=content_mode == "trade",
    )
    clips = step2_upscale.run(
        topic_key, raw_clips, skip_upscale=args.skip_upscale, force=args.force,
    )

    scripts = step3_script.run(
        topic_key,
        topic["name_zh"],
        topic["name_en"],
        topic["context"],
        lang,
        force=args.force,
        content_mode=content_mode,
    )

    episode_id = db.get_or_create_episode(topic_key, lang)
    db.update_episode(episode_id, status="building")
    db.set_step(episode_id, "fetch", "done", artifact=str(settings.raw_dir_for(topic_key)))
    db.set_step(episode_id, "upscale", "done")
    db.set_step(episode_id, "script", "done", artifact=str(scripts[lang]))

    script_path = scripts[lang]

    manifest = _do_step(
        db, episode_id, "tts",
        lambda: step4_tts.run(
            topic_key, script_path, lang, force=args.force, tts_engine=args.tts_engine,
        ),
        force=args.force,
    )

    output = _do_step(
        db, episode_id, "compose",
        lambda: step5_compose.run(topic_key, lang, clips, manifest, force=args.force),
        force=args.force,
    )

    if args.generate_thumbnail or args.ken_burns:
        output = _do_step(
            db, episode_id, "visual_polish",
            lambda: step8_visual_polish.run(
                topic_key,
                lang,
                topic,
                Path(output),
                script_path,
                generate_thumbnail=args.generate_thumbnail,
                thumbnail_mode=args.thumbnail_mode,
                ken_burns=args.ken_burns,
            ),
            force=args.force,
        )
    else:
        db.set_step(episode_id, "visual_polish", "pending")

    if args.skip_quality_gate:
        db.set_step(episode_id, "quality_gate", "skipped")
        log.info("跳过成片质检（--skip-quality-gate）")
    elif args.quality_gate:
        db.set_step(episode_id, "quality_gate", "running")
        try:
            report_path = run_quality_gate(
                topic_key,
                lang,
                output,
                script_path,
                strict=args.quality_gate_strict,
            )
            # 读取报告状态写入 DB
            import json as _json

            rep = _json.loads(Path(report_path).read_text(encoding="utf-8"))
            q_status = rep.get("status", "done")
            db_status = "done" if q_status == "pass" else q_status
            if db_status == "pass":
                db_status = "done"
            db.set_step(episode_id, "quality_gate", db_status, artifact=str(report_path))
            if q_status == "warning":
                log.warning("成片质检 warning（非 strict，继续后续步骤）")
        except QualityGateError as exc:
            db.set_step(
                episode_id,
                "quality_gate",
                "failed",
                error=exc.message,
                artifact=str(settings.episode_output_dir_for(topic_key, lang) / "quality_report.json"),
            )
            raise
    else:
        db.set_step(episode_id, "quality_gate", "pending")

    metadata = _do_step(
        db, episode_id, "metadata",
        lambda: step6_metadata.run(topic_key, script_path, lang, force=args.force),
        force=args.force,
    )

    title = step3_script.load_script(script_path).get("title", topic["name_zh"])
    db.update_episode(episode_id, title=title, output_path=str(output))

    thumb_path = settings.episode_output_dir_for(topic_key, lang) / "thumbnail.jpg"
    thumbnail_path = str(thumb_path) if thumb_path.exists() else None
    quality_report_path = settings.episode_output_dir_for(topic_key, lang) / "quality_report.json"
    metadata_path = Path(metadata)

    review_id: str | None = None
    youtube_video_id: str | None = None
    episode_status = "ready"

    if args.skip_upload:
        db.set_step(episode_id, "upload", "skipped")
        db.set_step(episode_id, "review", "skipped")
        db.update_episode(episode_id, status="ready")
        log.info("跳过上传，成片在 %s", output)
    else:
        # 上传路径必须走人工审核，不允许绕过
        privacy = "private"
        if args.upload_privacy != "private":
            log.warning(
                "审核模式强制 private 上传（忽略 --upload-privacy=%s）",
                args.upload_privacy,
            )
        try:
            video_id = _do_step(
                db, episode_id, "upload",
                lambda: step7_upload.run(output, metadata_path, privacy_status=privacy),
                force=args.force,
            )
            youtube_video_id = str(video_id)
            if args.upload_thumbnail and thumb_path.exists():
                try:
                    step7_upload.upload_thumbnail(youtube_video_id, thumb_path)
                except Exception as exc:  # noqa: BLE001
                    log.error("缩略图上传失败：%s", exc)

            review_id = add_to_review_queue(
                topic_key,
                lang,
                title,
                output,
                metadata_path,
                youtube_video_id,
                privacy,
                thumbnail_path=thumbnail_path,
                quality_report_path=quality_report_path if quality_report_path.exists() else None,
                status="pending_review",
            )
            db.set_step(episode_id, "review", "pending", artifact=review_id)
            db.update_episode(episode_id, youtube_id=youtube_video_id, status="pending_review")
            episode_status = "pending_review"
            log.info(
                "已 private 上传并进入审核队列（review_id=%s, video=%s）",
                review_id,
                youtube_video_id,
            )
            log.info("=== 流水线暂停：等待人工审核通过后再公开 / 打包成品 ===")
            log.info("  查看队列: python main.py --list-review")
            log.info("  批准:     python main.py --approve-review --review-id %s", review_id)
            log.info("  公开:     python main.py --publish-approved")
        except Exception as exc:  # noqa: BLE001
            review_id = add_failed_review_item(
                topic_key,
                lang,
                title,
                output,
                metadata_path,
                privacy,
                str(exc),
                thumbnail_path=thumbnail_path,
                quality_report_path=quality_report_path if quality_report_path.exists() else None,
            )
            db.set_step(episode_id, "upload", "failed", error=str(exc))
            db.set_step(episode_id, "review", "failed", artifact=review_id, error=str(exc))
            raise

    deliverable_path: str | None = None
    # 上传审核路径：审核通过并公开后再打包；本地 skip_upload 可立即打包
    if args.bundle_deliverable and args.skip_upload:
        try:
            dpath = bundle_episode(
                topic_key,
                lang,
                review_id=review_id,
                youtube_video_id=youtube_video_id,
            )
            deliverable_path = str(dpath)
            log.info("成品目录：%s", deliverable_path)
        except Exception as exc:  # noqa: BLE001
            log.error("成品打包失败：%s", exc)

    log.info("=== %s（%s）完成 ===", topic["name_zh"], lang)
    return EpisodeResult(
        trade=topic_key,
        lang=lang,
        output_path=str(output),
        thumbnail_path=thumbnail_path,
        review_id=review_id,
        youtube_video_id=youtube_video_id,
        deliverable_path=deliverable_path,
        episode_status=episode_status,
    )


def episode_args_from_namespace(args: argparse.Namespace) -> EpisodeArgs:
    topic_key = args.story if getattr(args, "story", None) else args.trade
    if getattr(args, "story", None):
        content_mode = "history"
    elif getattr(args, "mode", None) == "history":
        content_mode = "history"
    else:
        content_mode = "trade"
    return EpisodeArgs(
        trade=topic_key,
        lang=args.lang,
        skip_upload=args.skip_upload,
        skip_upscale=args.skip_upscale,
        force=args.force,
        generate_thumbnail=args.generate_thumbnail,
        thumbnail_mode=args.thumbnail_mode,
        ken_burns=args.ken_burns,
        upload_thumbnail=args.upload_thumbnail,
        quality_gate=not args.skip_quality_gate,
        quality_gate_strict=args.quality_gate_strict,
        skip_quality_gate=args.skip_quality_gate,
        require_review=args.require_review,
        upload_privacy=args.upload_privacy,
        public_after_review=args.public_after_review,
        bundle_deliverable=args.bundle_deliverable,
        tts_engine=args.tts_engine,
        content_mode=content_mode,
    )


def cmd_list_elevenlabs_voices() -> int:
    from pipeline.elevenlabs_client import format_voices_table, list_voices

    try:
        voices = list_voices()
    except Exception as exc:  # noqa: BLE001
        log.error("无法获取 ElevenLabs voices：%s", exc)
        return 1
    print(format_voices_table(voices))
    print(f"\ntotal: {len(voices)}")
    print(f"zh voice (config): {settings.elevenlabs_voice_zh}")
    print(f"en voice (config): {settings.elevenlabs_voice_en}")
    print(f"model: {settings.elevenlabs_model}")
    return 0


def cmd_test_elevenlabs(lang: str) -> int:
    from pipeline.elevenlabs_client import synthesize_to_wav, voice_id_for_lang

    out = settings.data_dir / "_elevenlabs_test.wav"
    sample = "这是 VanishingTrades 的 ElevenLabs 测试。" if lang == "zh" else "ElevenLabs test for VanishingTrades."
    try:
        synthesize_to_wav(sample, lang, out)
    except Exception as exc:  # noqa: BLE001
        log.error("ElevenLabs 测试失败：%s", exc)
        return 1
    print(f"ok: {out}")
    print(f"voice_id: {voice_id_for_lang(lang)}")
    return 0


def cmd_list_review(status: str | None = None) -> None:
    rows = list_review_queue(status)
    print(format_review_table(rows))


def cmd_publish_approved(limit: int | None, *, bundle: bool = True) -> int:
    items = find_approved_pending_publish(limit)
    if not items:
        log.info("没有待公开的 approved 审核项")
        print("published: 0")
        return 0

    db = Database()
    published = 0
    failed = 0

    for item in items:
        review_id = item["review_id"]
        trade_key = item["trade"]
        lang = item["lang"]
        video_id = item.get("youtube_video_id") or ""
        if not video_id:
            mark_publish_failed(review_id, "缺少 youtube_video_id")
            failed += 1
            continue

        log.info("公开 approved 项：%s（%s）", review_id, video_id)
        try:
            step7_upload.update_video_privacy(video_id, "public")
            mark_published(review_id)
            episode_id = db.get_or_create_episode(trade_key, lang)
            db.set_step(episode_id, "review", "published", artifact=review_id)
            db.update_episode(episode_id, youtube_id=video_id, status="published")
            published += 1
            log.info("已公开：https://youtu.be/%s", video_id)
            if bundle:
                try:
                    dpath = bundle_episode(
                        trade_key, lang, review_id=review_id, youtube_video_id=video_id,
                    )
                    log.info("审核通过后成品已打包：%s", dpath)
                except Exception as exc:  # noqa: BLE001
                    log.error("成品打包失败（已公开）：%s", exc)
        except Exception as exc:  # noqa: BLE001
            mark_publish_failed(review_id, str(exc))
            episode_id = db.get_or_create_episode(trade_key, lang)
            db.set_step(episode_id, "review", "failed", error=str(exc))
            failed += 1
            log.error("公开失败 %s：%s", review_id, exc)

    print(f"published: {published}")
    print(f"failed: {failed}")
    return 0 if failed == 0 else 1


def cmd_show_source_candidates(trade_key: str, limit: int = 20) -> int:
    """仅 IA 检索 + 评分，不下载、不调用 OpenAI。"""
    from config.settings import MIN_SOURCE_SCORE

    trades = get_trades()
    if trade_key not in trades:
        print(f"未知职业 '{trade_key}'。运行 `python main.py --trades` 查看可用 trade。")
        return 1

    trade = trades[trade_key]
    try:
        items = step1_fetch.show_source_candidates(
            trade_key,
            trade.get("ia_query"),
            trade.get("archive_queries"),
            trade.get("keywords"),
            limit=limit,
        )
    except Exception as exc:  # noqa: BLE001
        log.error("IA 检索失败：%s", exc)
        return 1

    if not items:
        print("未找到任何候选素材。")
        return 1

    queries = step1_fetch._resolve_queries(
        trade_key, trade.get("ia_query"), trade.get("archive_queries")
    )
    terms = list(
        dict.fromkeys(
            [k.strip() for k in (trade.get("keywords") or []) if k]
            + queries
        )
    )
    print(f"trade: {trade_key}  queries: {queries}")
    print(f"min_score: {MIN_SOURCE_SCORE}  min_relevance_hits: {source_quality.MIN_RELEVANCE_HITS}")
    print(f"{'PASS':<4} {'REL':<4} {'SCORE':<6} {'DL':<8} IDENTIFIER                    TITLE")
    print("-" * 95)
    pass_count = 0
    for item in items:
        score = source_quality.score_item(item)
        rel = source_quality.relevance_score(item, terms)
        ok = source_quality.passes_fetch_gate(item, terms)
        if ok:
            pass_count += 1
        ident = (item.get("identifier") or "")[:28]
        title = (item.get("title") or "")[:40]
        dl = item.get("downloads") or 0
        print(f"{'yes' if ok else 'no':<4} {rel:<4} {score:4.1f}  {dl:<8} {ident:<28} {title}")
    print(f"\nshown: {len(items)}  pass: {pass_count}")
    return 0


def cmd_list() -> None:
    db = Database()
    print(format_episode_table(db.list_episodes()))


def cmd_stories() -> None:
    entries = load_story_entries_sorted()
    if not entries:
        print("（stories_catalog.json 为空或不存在）")
        return
    header = f"{'STORY_ID':<28} {'TITLE_ZH':<16} {'ERA':<14} PRIORITY"
    print(header)
    print("-" * len(header))
    for e in entries:
        print(
            f"{e.get('id', ''):<28} {e.get('title_zh', ''):<16} "
            f"{e.get('era', ''):<14} {e.get('priority_score', '')}"
        )


def cmd_build_library(args: argparse.Namespace) -> int:
    from pathlib import Path as _Path

    from pipeline import asset_library

    asset_library.ensure_library_dirs()
    if args.import_raw_to_library:
        n = asset_library.import_raw_dirs()
        print(f"imported_from_raw: {n}")
    if args.build_library:
        cfg = _Path(args.library_config) if args.library_config else None
        summary = asset_library.build_library(
            config_path=cfg,
            per_query_limit=args.library_per_query,
            max_total=args.library_limit,
            target_total=args.library_target,
            max_per_round=args.library_max_per_round,
            force=args.library_force,
        )
        for key, val in summary.items():
            print(f"{key}: {val}")
    return 0


def cmd_list_library(args: argparse.Namespace) -> int:
    from pipeline import asset_library

    rows = asset_library.list_assets(
        usable=args.library_usable,
        category=args.library_category,
    )
    print(asset_library.format_table(rows, limit=args.library_list_limit))
    return 0


def cmd_library_stats() -> int:
    from pipeline import asset_library

    s = asset_library.stats()
    print(f"total: {s['total']}")
    print(f"total_size_mb: {s['total_size_mb']}")
    print(f"by_usable: {s['by_usable']}")
    print(f"by_source_group: {s['by_source_group']}")
    print(f"index_csv: {s['index_csv']}")
    print(f"videos_dir: {s['videos_dir']}")
    return 0


def cmd_purge_library() -> int:
    from pipeline import asset_library

    result = asset_library.purge_unsuitable(delete_files=True)
    print(f"removed: {len(result['removed'])}")
    for ident in result["removed"]:
        reason = result["reasons"].get(ident, "")
        print(f"  - {ident}: {reason}")
    print(f"deleted_raw_files: {result['deleted_raw_files']}")
    print(f"remaining: {result['remaining']}")
    return 0


def cmd_verify_library(repair: bool = False) -> int:
    from pipeline import asset_library

    report = asset_library.verify_library(repair=repair)
    print(f"indexed: {report['total_indexed']}")
    print(f"ok: {report['ok']}")
    print(f"issues: {len(report['issues'])}")
    print(f"orphan_files: {len(report['orphan_files'])}")
    if report.get("repaired"):
        print(f"repaired: {len(report['repaired'])}")
    if report.get("repair_failed"):
        print(f"repair_failed: {len(report['repair_failed'])}")
    print(f"passed: {report['passed']}")
    for item in report["issues"][:30]:
        print(f"  - {item['asset_id']}: {item['reason']} ({item.get('path', '')})")
    if len(report["issues"]) > 30:
        print(f"  ... 还有 {len(report['issues']) - 30} 条，见 verification_report.json")
    print(f"report: {asset_library.library_root() / 'verification_report.json'}")
    return 0 if report["passed"] else 1


def cmd_trades() -> None:
    entries = load_catalog_entries_sorted()
    if entries:
        header = f"{'TRADE':<28} {'TITLE_EN':<28} {'TITLE_ZH':<12} PRIORITY"
        print(header)
        print("-" * len(header))
        for e in entries:
            print(
                f"{e['trade']:<28} {e.get('title_en', ''):<28} "
                f"{e.get('title_zh', ''):<12} {e.get('priority_score', 0)}"
            )
        return
    trades = get_trades()
    for key in sorted(trades):
        t = trades[key]
        print(f"{key:<28} {t.get('name_en', ''):<28} {t.get('name_zh', '')}")


def _batch_overrides(args: argparse.Namespace) -> dict[str, bool | str]:
    overrides: dict[str, bool | str] = {}
    if args.skip_upload:
        overrides["skip_upload"] = True
    if args.skip_upscale:
        overrides["skip_upscale"] = True
    if args.generate_thumbnail:
        overrides["generate_thumbnail"] = True
    if args.ken_burns:
        overrides["ken_burns"] = True
    if args.upload_thumbnail:
        overrides["upload_thumbnail"] = True
    overrides["thumbnail_mode"] = args.thumbnail_mode
    if args.skip_quality_gate:
        overrides["skip_quality_gate"] = True
    if args.quality_gate_strict:
        overrides["quality_gate_strict"] = True
    overrides["require_review"] = args.require_review
    overrides["upload_privacy"] = args.upload_privacy
    overrides["public_after_review"] = args.public_after_review
    overrides["bundle_deliverable"] = args.bundle_deliverable
    overrides["generate_thumbnail"] = True
    overrides["tts_engine"] = getattr(args, "tts_engine", "auto")
    return overrides


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="VanishingTrades 消失的行业 —— 全自动纪录片流水线",
    )
    parser.add_argument("--trade", help="职业 key（见 --trades）")
    parser.add_argument(
        "--story",
        help="历史往事选题 id（见 --stories）；画面用公域老胶片，旁白讲时代与记忆",
    )
    parser.add_argument(
        "--mode",
        choices=["trade", "history"],
        default=None,
        help="内容模式：trade=消失职业，history=历史往事（与 --story 等效）",
    )
    parser.add_argument(
        "--lang", choices=["zh", "en", "both"], default="zh", help="语言（默认 zh）"
    )
    parser.add_argument("--skip-upload", action="store_true", help="不上传，只本地出片")
    parser.add_argument(
        "--tts-engine",
        choices=["auto", "elevenlabs", "say", "cosyvoice"],
        default="auto",
        help="TTS：auto=有 Key 用 ElevenLabs，否则 say；cosyvoice=本地 CosyVoice2",
    )
    parser.add_argument(
        "--list-elevenlabs-voices",
        action="store_true",
        help="列出 ElevenLabs 账号可用 voice",
    )
    parser.add_argument(
        "--test-elevenlabs",
        action="store_true",
        help="用 ElevenLabs 合成一句测试音频（data/_elevenlabs_test.wav）",
    )
    parser.add_argument("--skip-upscale", action="store_true", help="跳过 Real-ESRGAN 超分")
    parser.add_argument("--force", action="store_true", help="忽略已完成状态，强制重跑各步骤")
    parser.add_argument("--list", action="store_true", help="列出所有已制作的集数")
    parser.add_argument("--trades", action="store_true", help="列出职业选题")
    parser.add_argument("--stories", action="store_true", help="列出历史往事选题")
    parser.add_argument(
        "--generate-thumbnail",
        action="store_true",
        help="生成 YouTube 缩略图（默认不启用）",
    )
    parser.add_argument(
        "--thumbnail-mode",
        choices=["frame", "ai"],
        default="frame",
        help="缩略图底图：frame=抽帧 / ai=OpenAI 图像（失败自动 fallback frame）",
    )
    parser.add_argument(
        "--ken-burns",
        action="store_true",
        help="为成片施加轻微 Ken Burns 平移缩放（默认不启用）",
    )
    parser.add_argument(
        "--upload-thumbnail",
        action="store_true",
        help="上传成功后把 thumbnail.jpg 设为 YouTube 封面（需 --generate-thumbnail）",
    )
    parser.add_argument(
        "--batch",
        metavar="CSV",
        help="批量队列 CSV 路径（如 data/queue/episodes.csv）",
    )
    parser.add_argument(
        "--batch-limit",
        type=int,
        default=None,
        metavar="N",
        help="本次 batch 最多处理 N 行",
    )
    parser.add_argument(
        "--batch-force",
        action="store_true",
        help="重跑 CSV 中 done/failed 行（配合 batch 使用）",
    )
    parser.add_argument(
        "--batch-only-pending",
        action="store_true",
        help="batch 仅处理 status=pending 的行",
    )
    parser.add_argument(
        "--batch-from-catalog",
        action="store_true",
        help="从 trades_catalog.json 按 priority_score 生成临时队列并执行",
    )
    parser.add_argument(
        "--batch-top",
        type=int,
        default=10,
        metavar="N",
        help="--batch-from-catalog 时取评分最高的 N 个职业（默认 10）",
    )
    parser.add_argument(
        "--batch-lang",
        choices=["zh", "en", "both"],
        default="zh",
        help="--batch-from-catalog 时的语言（默认 zh）",
    )
    parser.add_argument(
        "--quality-gate",
        action="store_true",
        default=True,
        help="upload 前执行成片质检（默认开启）",
    )
    parser.add_argument(
        "--skip-quality-gate",
        action="store_true",
        help="跳过 upload 前成片质检（默认开启质检）",
    )
    parser.add_argument(
        "--quality-gate-strict",
        action="store_true",
        help="严格质检：warning 也阻断 metadata / upload",
    )
    parser.add_argument(
        "--require-review",
        action="store_true",
        default=True,
        help="上传后进入人工审核队列（上传路径强制开启）",
    )
    parser.add_argument(
        "--no-require-review",
        dest="require_review",
        action="store_false",
        help="已废弃：上传路径始终需人工审核；仅 --skip-upload 本地模式可跳过",
    )
    parser.add_argument(
        "--upload-privacy",
        choices=["private", "unlisted", "public"],
        default="private",
        help="YouTube 上传隐私状态（默认 private）",
    )
    parser.add_argument(
        "--public-after-review",
        action="store_true",
        default=False,
        help="approve 后自动公开（默认关闭，用 --publish-approved）",
    )
    parser.add_argument(
        "--approve-review",
        action="store_true",
        help="批准 review_id；公开需再跑 --publish-approved",
    )
    parser.add_argument(
        "--reject-review",
        action="store_true",
        help="拒绝 review_id（配合 --review-id）",
    )
    parser.add_argument(
        "--review-id",
        metavar="ID",
        help="审核项 review_id（配合 --approve-review / --reject-review）",
    )
    parser.add_argument(
        "--list-review",
        action="store_true",
        help="列出人工审核队列",
    )
    parser.add_argument(
        "--publish-approved",
        action="store_true",
        help="将 approved 项 privacyStatus 改为 public",
    )
    parser.add_argument(
        "--review-limit",
        type=int,
        default=None,
        metavar="N",
        help="--publish-approved 时最多处理 N 条（默认全部）",
    )
    parser.add_argument(
        "--show-source-candidates",
        action="store_true",
        help="仅检索 Internet Archive 并打印素材评分（不下载、不调用 OpenAI）",
    )
    parser.add_argument(
        "--build-library",
        action="store_true",
        help="从 IA 下载公域视频到 data/asset_library/（见 config/asset_library_queries.json）",
    )
    parser.add_argument(
        "--import-raw-to-library",
        action="store_true",
        help="将 data/raw 与 data/samples 已有 mp4 导入素材库索引",
    )
    parser.add_argument(
        "--list-library",
        action="store_true",
        help="列出素材库条目（人工标注见 asset_library.csv）",
    )
    parser.add_argument(
        "--library-stats",
        action="store_true",
        help="素材库统计",
    )
    parser.add_argument(
        "--purge-library",
        action="store_true",
        help="删除 blocklist + 非公域/不适合 YouTube 的素材文件与索引",
    )
    parser.add_argument(
        "--verify-library",
        action="store_true",
        help="校验素材库文件是否可播放（ffprobe）",
    )
    parser.add_argument(
        "--repair-library",
        action="store_true",
        help="与 --verify-library 合用：删除损坏条目并强制重下",
    )
    parser.add_argument(
        "--library-config",
        metavar="PATH",
        help="素材库检索配置 JSON（默认 config/asset_library_queries.json）",
    )
    parser.add_argument(
        "--library-per-query",
        type=int,
        default=None,
        metavar="N",
        help="每个检索词最多下载 N 条（默认读配置文件）",
    )
    parser.add_argument(
        "--library-limit",
        type=int,
        default=None,
        metavar="N",
        help="本轮最多新增 N 条（默认读配置文件）",
    )
    parser.add_argument(
        "--library-target",
        type=int,
        default=None,
        metavar="N",
        help="素材库总条数目标（如 300，自动补足差额）",
    )
    parser.add_argument(
        "--library-max-per-round",
        type=int,
        default=None,
        metavar="N",
        help="单轮最多新增 N 条（避免一轮下载数小时）",
    )
    parser.add_argument(
        "--library-force",
        action="store_true",
        help="强制重新下载已存在条目",
    )
    parser.add_argument(
        "--library-usable",
        choices=["pending", "yes", "no"],
        default=None,
        help="--list-library 时按 usable 过滤",
    )
    parser.add_argument(
        "--library-category",
        default=None,
        metavar="TEXT",
        help="--list-library 时按 category 过滤",
    )
    parser.add_argument(
        "--library-list-limit",
        type=int,
        default=50,
        metavar="N",
        help="--list-library 显示条数（默认 50）",
    )
    parser.add_argument(
        "--source-limit",
        type=int,
        default=20,
        metavar="N",
        help="--show-source-candidates 显示条数（默认 20）",
    )
    parser.add_argument(
        "--local-production",
        action="store_true",
        help="本地成品：--skip-upscale --skip-upload --no-require-review --skip-quality-gate --generate-thumbnail --bundle-deliverable",
    )
    parser.add_argument(
        "--bundle-deliverable",
        action="store_true",
        default=True,
        help="本地 skip_upload 时打包成品到 data/deliverables/（上传路径在 --publish-approved 后打包）",
    )
    parser.add_argument(
        "--no-bundle-deliverable",
        dest="bundle_deliverable",
        action="store_false",
        help="跳过成品打包",
    )
    args = parser.parse_args(argv)
    if args.local_production:
        args.skip_upscale = True
        args.skip_upload = True
        args.require_review = False
        args.skip_quality_gate = True
        args.generate_thumbnail = True
        args.bundle_deliverable = True
    elif not args.skip_upload and not args.require_review:
        log.warning("--no-require-review 对上传无效，已强制开启人工审核")
        args.require_review = True
    args.quality_gate = bool(args.quality_gate) and not args.skip_quality_gate

    if args.list:
        cmd_list()
        return 0

    if args.trades:
        cmd_trades()
        return 0

    if args.stories:
        cmd_stories()
        return 0

    if args.list_elevenlabs_voices:
        return cmd_list_elevenlabs_voices()

    if args.test_elevenlabs:
        return cmd_test_elevenlabs(args.lang if args.lang != "both" else "zh")

    if args.list_review:
        cmd_list_review()
        return 0

    if args.approve_review:
        if not args.review_id:
            parser.error("--approve-review 需要 --review-id")
        row = approve_review_item(args.review_id)
        db = Database()
        episode_id = db.get_or_create_episode(row["trade"], row["lang"])
        db.set_step(episode_id, "review", "approved", artifact=args.review_id)
        db.update_episode(episode_id, status="approved")
        print(f"approved: {args.review_id}")
        print("下一步: python main.py --publish-approved")
        if args.public_after_review:
            return cmd_publish_approved(1)
        return 0

    if args.reject_review:
        if not args.review_id:
            parser.error("--reject-review 需要 --review-id")
        row = reject_review_item(args.review_id)
        db = Database()
        episode_id = db.get_or_create_episode(row["trade"], row["lang"])
        db.set_step(episode_id, "review", "rejected", artifact=args.review_id)
        db.update_episode(episode_id, status="rejected")
        print(f"rejected: {args.review_id}")
        return 0

    if args.publish_approved:
        return cmd_publish_approved(args.review_limit)

    if args.show_source_candidates:
        if not args.trade:
            parser.error("--show-source-candidates 需要 --trade")
        return cmd_show_source_candidates(args.trade, args.source_limit)

    if args.build_library or args.import_raw_to_library:
        return cmd_build_library(args)

    if args.list_library:
        return cmd_list_library(args)

    if args.library_stats:
        return cmd_library_stats()

    if args.purge_library:
        return cmd_purge_library()

    if args.verify_library:
        return cmd_verify_library(repair=args.repair_library)

    if args.batch_from_catalog:
        from pipeline.batch import print_summary, run_batch_from_catalog

        overrides = _batch_overrides(args)
        try:
            summary = run_batch_from_catalog(
                top=args.batch_top,
                lang=args.batch_lang,
                limit=args.batch_limit,
                batch_force=args.batch_force,
                only_pending=args.batch_only_pending,
                overrides=overrides,
            )
            print_summary(summary)
            return 0 if summary["status"] != "error" else 1
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            log.error("Catalog batch 无法启动：%s", exc)
            return 1

    if args.batch:
        from pipeline.batch import print_summary, run_batch

        overrides = _batch_overrides(args)
        try:
            summary = run_batch(
                args.batch,
                limit=args.batch_limit,
                batch_force=args.batch_force,
                only_pending=args.batch_only_pending,
                overrides=overrides,
            )
            print_summary(summary)
            return 0 if summary["status"] != "error" else 1
        except (FileNotFoundError, ValueError, RuntimeError) as exc:
            log.error("Batch 无法启动：%s", exc)
            return 1

    if not args.trade and not args.story:
        parser.error("需要 --trade 或 --story（或用 --batch / --list / --trades / --stories）")

    if args.trade and args.story:
        parser.error("请只指定 --trade 或 --story 之一")

    if args.lang == "both":
        for lg in ("zh", "en"):
            ep_args = episode_args_from_namespace(args)
            ep_args.lang = lg
            try:
                run_episode(ep_args)
            except SystemExit:
                raise
            except Exception:  # noqa: BLE001
                log.error("流水线中断（%s）：\n%s", lg, traceback.format_exc())
                return 1
        return 0

    try:
        run_episode(episode_args_from_namespace(args))
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        log.error("流水线中断：\n%s", traceback.format_exc())
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
