"""批量生产队列：读取 episodes.csv，逐行调用 run_episode。"""

from __future__ import annotations

import csv
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import settings
from pipeline.log import get_logger

log = get_logger("batch")

REQUIRED_COLUMNS = (
    "trade",
    "lang",
    "skip_upscale",
    "generate_thumbnail",
    "thumbnail_mode",
    "ken_burns",
    "skip_upload",
    "upload_thumbnail",
    "status",
)

TRACKING_COLUMNS = (
    "started_at",
    "finished_at",
    "error",
    "output_path",
    "thumbnail_path",
    "review_id",
    "youtube_video_id",
)

ALL_COLUMNS = tuple(REQUIRED_COLUMNS) + tuple(TRACKING_COLUMNS)

VALID_LANGS = frozenset({"zh", "en"})
VALID_THUMB_MODES = frozenset({"frame", "ai"})
VALID_STATUSES = frozenset({"pending", "running", "done", "failed", "pending_review"})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse_bool(raw: str) -> bool:
    v = (raw or "").strip().lower()
    if v in ("true", "1", "yes", "y"):
        return True
    if v in ("false", "0", "no", "n", ""):
        return False
    raise ValueError(f"无效的布尔值：{raw!r}")


def _resolve_csv_path(path: str | Path) -> Path:
    p = Path(path)
    if not p.is_absolute():
        p = settings.root / p
    return p


def _check_output_writable() -> None:
    settings.ensure_dirs()
    probe = settings.output_dir / ".batch_write_probe"
    try:
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        raise RuntimeError(f"输出目录不可写：{settings.output_dir}") from exc


def _validate_row(row: dict[str, str], line_no: int) -> None:
    missing = [c for c in REQUIRED_COLUMNS if c not in row]
    if missing:
        raise ValueError(f"CSV 第 {line_no} 行缺少字段：{missing}")

    lang = row["lang"].strip().lower()
    if lang not in VALID_LANGS:
        raise ValueError(f"CSV 第 {line_no} 行 lang 无效：{row['lang']}（仅 zh/en）")

    mode = row["thumbnail_mode"].strip().lower()
    if mode not in VALID_THUMB_MODES:
        raise ValueError(f"CSV 第 {line_no} 行 thumbnail_mode 无效：{row['thumbnail_mode']}")

    status = row.get("status", "pending").strip().lower()
    if status and status not in VALID_STATUSES:
        raise ValueError(f"CSV 第 {line_no} 行 status 无效：{row['status']}")


def _normalize_row(row: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for col in ALL_COLUMNS:
        out[col] = (row.get(col) or "").strip()
    if not out["status"]:
        out["status"] = "pending"
    return out


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"找不到队列文件：{path}")
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError(f"CSV 无表头：{path}")
        fields = [h.strip() for h in reader.fieldnames]
        missing = [c for c in REQUIRED_COLUMNS if c not in fields]
        if missing:
            raise ValueError(f"CSV 缺少必需列：{missing}")
        rows = []
        for i, raw in enumerate(reader, start=2):
            row = {k.strip(): (v or "").strip() for k, v in raw.items()}
            _validate_row(row, i)
            rows.append(_normalize_row(row))
        return rows


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(ALL_COLUMNS), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "") for c in ALL_COLUMNS})


def _should_select(row: dict[str, str], only_pending: bool, batch_force: bool) -> bool:
    status = row["status"].lower()
    if only_pending:
        return status == "pending"
    if batch_force:
        return status in ("pending", "failed", "done")
    return status == "pending"


def _row_to_episode_args(row: dict[str, str], overrides: dict[str, Any]) -> Any:
    """构建 EpisodeArgs（延迟导入避免循环依赖）。"""
    from main import EpisodeArgs  # noqa: PLC0415

    skip_upload = _parse_bool(row["skip_upload"])
    skip_upscale = _parse_bool(row["skip_upscale"])
    if overrides.get("skip_upload"):
        skip_upload = True
    if overrides.get("skip_upscale"):
        skip_upscale = True
    return EpisodeArgs(
        trade=row["trade"].strip(),
        lang=row["lang"].strip().lower(),
        skip_upload=skip_upload,
        skip_upscale=skip_upscale,
        force=bool(overrides.get("force")),
        generate_thumbnail=_parse_bool(row["generate_thumbnail"]),
        thumbnail_mode=row["thumbnail_mode"].strip().lower(),
        ken_burns=_parse_bool(row["ken_burns"]),
        upload_thumbnail=_parse_bool(row["upload_thumbnail"]),
        quality_gate=not bool(overrides.get("skip_quality_gate")),
        quality_gate_strict=bool(overrides.get("quality_gate_strict")),
        skip_quality_gate=bool(overrides.get("skip_quality_gate")),
        require_review=bool(overrides.get("require_review", True)),
        upload_privacy=str(overrides.get("upload_privacy", "private")),
        public_after_review=bool(overrides.get("public_after_review", False)),
        bundle_deliverable=bool(overrides.get("bundle_deliverable", True)),
        tts_engine=str(overrides.get("tts_engine", "auto")),
    )


def _default_queue_row(trade: str, lang: str, overrides: dict[str, Any]) -> dict[str, str]:
    return {
        "trade": trade,
        "lang": lang,
        "skip_upscale": "true" if overrides.get("skip_upscale") else "false",
        "generate_thumbnail": "true" if overrides.get("generate_thumbnail", True) else "false",
        "thumbnail_mode": overrides.get("thumbnail_mode", "frame"),
        "ken_burns": "true" if overrides.get("ken_burns", False) else "false",
        "skip_upload": "true" if overrides.get("skip_upload") else "false",
        "upload_thumbnail": "true" if overrides.get("upload_thumbnail") else "false",
        "status": "pending",
        "started_at": "",
        "finished_at": "",
        "error": "",
        "output_path": "",
        "thumbnail_path": "",
        "review_id": "",
        "youtube_video_id": "",
    }


def build_rows_from_catalog(
    top: int,
    lang: str,
    overrides: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    from pipeline.catalog import load_catalog_entries_sorted  # noqa: PLC0415

    overrides = overrides or {}
    entries = load_catalog_entries_sorted()[:top]
    if not entries:
        raise RuntimeError("trades_catalog.json 不存在或为空，请先运行 scripts/build_trade_catalog.py")
    langs = ["zh", "en"] if lang == "both" else [lang]
    rows: list[dict[str, str]] = []
    for entry in entries:
        for lg in langs:
            rows.append(_default_queue_row(entry["trade"], lg, overrides))
    return rows


def run_batch_from_catalog(
    *,
    top: int,
    lang: str,
    limit: int | None = None,
    batch_force: bool = False,
    only_pending: bool = False,
    overrides: dict[str, Any] | None = None,
    csv_path: str | Path | None = None,
) -> dict[str, Any]:
    """从 catalog 生成临时队列 CSV 并执行 batch。"""
    path = _resolve_csv_path(csv_path or settings.root / "data/queue/_catalog_batch_temp.csv")
    rows = build_rows_from_catalog(top, lang, overrides)
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(path, rows)
    log.info("已从 catalog 生成临时队列：%s（%d 行）", path.name, len(rows))
    summary = run_batch(
        path,
        limit=limit,
        batch_force=batch_force,
        only_pending=only_pending,
        overrides=overrides,
    )
    summary["catalog_top"] = top
    summary["catalog_lang"] = lang
    return summary


def run_batch(
    csv_path: str | Path,
    *,
    limit: int | None = None,
    batch_force: bool = False,
    only_pending: bool = False,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """执行批量队列，返回汇总统计。"""
    from main import run_episode  # noqa: PLC0415

    path = _resolve_csv_path(csv_path)
    _check_output_writable()
    rows = _read_csv(path)
    overrides = overrides or {}

    eligible = [
        i for i, row in enumerate(rows) if _should_select(row, only_pending, batch_force)
    ]
    selected_idx = eligible
    if limit is not None and limit > 0:
        selected_idx = eligible[:limit]
    skipped = len(rows) - len(selected_idx)

    completed = 0
    failed = 0

    for i in selected_idx:
        row = rows[i]
        row["status"] = "running"
        row["started_at"] = _now()
        row["error"] = ""
        _write_csv(path, rows)

        log.info("=== Batch [%d] %s / %s ===", i + 1, row["trade"], row["lang"])
        try:
            overrides_run = dict(overrides)
            if batch_force:
                overrides_run["force"] = True
            args = _row_to_episode_args(row, overrides_run)
            result = run_episode(args)
            row["status"] = (
                "pending_review" if result.episode_status == "pending_review" else "done"
            )
            row["finished_at"] = _now()
            row["output_path"] = result.output_path or ""
            row["thumbnail_path"] = result.thumbnail_path or ""
            row["review_id"] = result.review_id or ""
            row["youtube_video_id"] = result.youtube_video_id or ""
            row["error"] = ""
            completed += 1
        except Exception as exc:  # noqa: BLE001 - 单集失败不中断 batch
            from pipeline.quality_gate import QualityGateError  # noqa: PLC0415

            row["status"] = "failed"
            row["finished_at"] = _now()
            if isinstance(exc, QualityGateError):
                row["error"] = exc.message
            else:
                row["error"] = str(exc)
            log.error("Batch 行失败 %s/%s：%s\n%s", row["trade"], row["lang"], exc, traceback.format_exc())
            failed += 1

        _write_csv(path, rows)

    status = "ok" if failed == 0 else ("warning" if completed > 0 else "error")
    summary = {
        "total_rows": len(rows),
        "selected_rows": len(selected_idx),
        "completed": completed,
        "failed": failed,
        "skipped": skipped,
        "updated_csv_path": str(path.relative_to(settings.root)),
        "status": status,
    }
    return summary


def print_summary(summary: dict[str, Any]) -> None:
    print(f"total_rows: {summary['total_rows']}")
    print(f"selected_rows: {summary['selected_rows']}")
    print(f"completed: {summary['completed']}")
    print(f"failed: {summary['failed']}")
    print(f"skipped: {summary['skipped']}")
    print(f"updated_csv_path: {summary['updated_csv_path']}")
    print(f"status: {summary['status']}")
