"""公域素材库 —— 下载、索引、供人工标注后再进入配音合成流水线。"""

from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import settings
from pipeline import ffmpeg, source_quality
from pipeline.log import get_logger
from pipeline.step1_fetch import (
    _import_ia,
    _MAX_LIBRARY_FILE_BYTES,
    _pick_video_file,
    search_items,
)

log = get_logger("asset_library")

INDEX_COLUMNS = (
    "asset_id",
    "identifier",
    "title",
    "local_path",
    "source_url",
    "licenseurl",
    "duration_sec",
    "width",
    "height",
    "file_size_mb",
    "source_query",
    "source_group",
    "downloads",
    "category",
    "scene_type",
    "usable",
    "notes",
    "downloaded_at",
    "tagged_at",
)

USABLE_VALUES = frozenset({"pending", "yes", "no", ""})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def library_root() -> Path:
    return settings.asset_library_dir


def videos_dir() -> Path:
    return library_root() / "videos"


def index_csv_path() -> Path:
    return library_root() / "asset_library.csv"


def queries_config_path() -> Path:
    return settings.root / "config" / "asset_library_queries.json"


def ensure_library_dirs() -> None:
    videos_dir().mkdir(parents=True, exist_ok=True)
    library_root().mkdir(parents=True, exist_ok=True)
    if not index_csv_path().exists():
        with index_csv_path().open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(INDEX_COLUMNS))
            writer.writeheader()


def _read_rows() -> list[dict[str, str]]:
    ensure_library_dirs()
    with index_csv_path().open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            return []
        rows: list[dict[str, str]] = []
        for raw in reader:
            row = {k.strip(): (v or "").strip() for k, v in raw.items()}
            if not row.get("asset_id"):
                continue
            for col in INDEX_COLUMNS:
                row.setdefault(col, "")
            rows.append(row)
        return rows


def _write_rows(rows: list[dict[str, str]]) -> None:
    ensure_library_dirs()
    with index_csv_path().open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(INDEX_COLUMNS), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "") for c in INDEX_COLUMNS})


def _find_row(rows: list[dict[str, str]], asset_id: str) -> dict[str, str] | None:
    for row in rows:
        if row.get("asset_id") == asset_id:
            return row
    return None


def _safe_filename(name: str) -> str:
    return Path(name).name.replace("/", "_")


def _video_dest(identifier: str, fname: str) -> Path:
    return videos_dir() / f"{identifier}__{_safe_filename(fname)}"


def _video_usable(path: Path, *, min_bytes: int = 1024) -> bool:
    """文件存在、非空且 ffprobe 可读。"""
    try:
        if not path.is_file() or path.stat().st_size < min_bytes:
            return False
        ffmpeg.probe_media(path)
        return True
    except Exception:  # noqa: BLE001
        return False


def _probe_row_fields(path: Path) -> dict[str, Any]:
    try:
        info = ffmpeg.probe_media(path)
    except Exception as exc:  # noqa: BLE001
        log.warning("ffprobe 失败 %s：%s", path.name, exc)
        return {}
    return {
        "duration_sec": f"{info.get('duration', 0):.1f}",
        "width": str(info.get("width") or ""),
        "height": str(info.get("height") or ""),
        "file_size_mb": f"{path.stat().st_size / (1024 * 1024):.1f}",
    }


def _make_row(
    identifier: str,
    item: dict,
    local_path: Path,
    source_query: str,
    source_group: str,
) -> dict[str, str]:
    probe = _probe_row_fields(local_path)
    title = (item.get("title") or identifier).strip()
    return {
        "asset_id": identifier,
        "identifier": identifier,
        "title": title,
        "local_path": str(local_path.resolve()),
        "source_url": f"https://archive.org/details/{identifier}",
        "licenseurl": (item.get("licenseurl") or "").strip(),
        "duration_sec": probe.get("duration_sec", ""),
        "width": probe.get("width", ""),
        "height": probe.get("height", ""),
        "file_size_mb": probe.get("file_size_mb", ""),
        "source_query": source_query,
        "source_group": source_group,
        "downloads": str(item.get("downloads") or ""),
        "category": "",
        "scene_type": "",
        "usable": "pending",
        "notes": "",
        "downloaded_at": _now(),
        "tagged_at": "",
    }


def download_item(
    item: dict,
    source_query: str,
    source_group: str,
    *,
    force: bool = False,
) -> dict[str, str] | None:
    """下载单条 IA 条目到素材库；已存在则更新索引（不重复下载）。"""
    if not source_quality.is_public_domain(item):
        return None
    identifier = item.get("identifier")
    if not identifier:
        return None
    if is_blocked(identifier):
        _delete_library_files_for_id(identifier)
        log.debug("跳过 blocklist 素材：%s", identifier)
        return None

    ia = _import_ia()
    try:
        ia_item = ia.get_item(identifier)
        files = [f.__dict__ if hasattr(f, "__dict__") else dict(f) for f in ia_item.files]
    except Exception as exc:  # noqa: BLE001
        log.warning("读取条目 %s 失败：%s", identifier, exc)
        return None

    chosen = _pick_video_file(
        files,
        max_bytes=_MAX_LIBRARY_FILE_BYTES,
        allow_derivative_names=True,
    )
    if not chosen:
        log.warning("条目 %s 无合适视频文件", identifier)
        return None

    fname = chosen["name"]
    dest = _video_dest(identifier, fname)
    rows = _read_rows()
    existing = _find_row(rows, identifier)

    if dest.exists() and not force:
        if _video_usable(dest):
            if existing:
                return existing
            row = _make_row(identifier, item, dest, source_query, source_group)
            rows.append(row)
            _write_rows(rows)
            log.info("已索引现有文件：%s", identifier)
            return row
        log.warning("本地文件损坏或为空，重新下载：%s", identifier)
        dest.unlink(missing_ok=True)

    if existing and not force:
        ep = Path(existing.get("local_path", ""))
        if ep.exists() and _video_usable(ep):
            return existing
        if ep.exists():
            ep.unlink(missing_ok=True)
        rows = [r for r in rows if r.get("asset_id") != identifier]
        _write_rows(rows)
        existing = None

    log.info("下载素材库 %s / %s（%s）", identifier, fname, source_group)
    try:
        ia.download(
            identifier,
            files=[fname],
            destdir=str(videos_dir()),
            no_directory=True,
            ignore_existing=not force,
            retries=2,
        )
        src = videos_dir() / Path(fname).name
        if src.exists() and src != dest:
            if dest.exists():
                dest.unlink()
            src.rename(dest)
    except Exception as exc:  # noqa: BLE001
        log.warning("下载 %s 失败：%s", identifier, exc)
        return None

    if not dest.exists():
        return None

    if not _video_usable(dest):
        log.warning("下载完成但文件不可用，删除：%s", dest.name)
        dest.unlink(missing_ok=True)
        return None

    row = _make_row(identifier, item, dest, source_query, source_group)
    if existing:
        row["category"] = existing.get("category", "")
        row["scene_type"] = existing.get("scene_type", "")
        row["usable"] = existing.get("usable", "pending") or "pending"
        row["notes"] = existing.get("notes", "")
        row["tagged_at"] = existing.get("tagged_at", "")
        rows = [r for r in rows if r.get("asset_id") != identifier]
    rows.append(row)
    _write_rows(rows)
    return row


def load_queries_config(path: Path | None = None) -> dict[str, Any]:
    p = path or queries_config_path()
    if not p.exists():
        raise FileNotFoundError(f"找不到素材库检索配置：{p}")
    return json.loads(p.read_text(encoding="utf-8"))


def blocklist_path() -> Path:
    return settings.root / "config" / "asset_library_blocklist.json"


def load_blocklist_ids() -> set[str]:
    path = blocklist_path()
    if not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {
        str(e["id"]).strip()
        for e in data.get("blocked", [])
        if e.get("id")
    }


def load_blocklist_entries() -> list[dict[str, str]]:
    path = blocklist_path()
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        {"id": str(e["id"]).strip(), "reason": str(e.get("reason") or "")}
        for e in data.get("blocked", [])
        if e.get("id")
    ]


def is_blocked(identifier: str) -> bool:
    return identifier.strip() in load_blocklist_ids()


def _delete_library_files_for_id(identifier: str) -> int:
    """删除素材库 videos 目录下该 identifier 的所有 mp4。"""
    ident = identifier.strip()
    if not ident:
        return 0
    deleted = 0
    for p in videos_dir().glob(f"{ident}__*.mp4"):
        if p.is_file():
            p.unlink()
            deleted += 1
            log.info("已删除 blocklist 文件：%s", p)
    return deleted


def remove_assets(asset_ids: list[str], *, delete_files: bool = True) -> list[str]:
    """从索引删除并可选删除本地视频文件。"""
    ids = {a.strip() for a in asset_ids if a and a.strip()}
    if not ids:
        return []
    rows = _read_rows()
    removed: list[str] = []
    kept: list[dict[str, str]] = []
    for row in rows:
        aid = row.get("asset_id", "")
        if aid in ids:
            removed.append(aid)
            if delete_files:
                p = Path(row.get("local_path") or "")
                if p.exists():
                    p.unlink()
                    log.info("已删除文件：%s", p)
            continue
        kept.append(row)
    if removed:
        _write_rows(kept)
        log.info("已从素材库移除 %d 条", len(removed))
    return removed


def purge_unsuitable(*, delete_files: bool = True) -> dict[str, Any]:
    """删除 blocklist 条目 + 索引中明确非公域的素材。"""
    import internetarchive as ia  # noqa: PLC0415

    to_remove: dict[str, str] = {}
    for entry in load_blocklist_entries():
        to_remove[entry["id"]] = entry["reason"]

    rows = _read_rows()
    for row in rows:
        ident = row.get("asset_id", "")
        lic = (row.get("licenseurl") or "").strip()
        item = {"identifier": ident, "licenseurl": lic, "mediatype": "movies"}
        if lic and not source_quality.is_public_domain(item):
            to_remove[ident] = f"非公域许可：{lic}"

    # 无 license 的导入项：查 IA
    for row in rows:
        ident = row.get("asset_id", "")
        if ident in to_remove:
            continue
        if (row.get("licenseurl") or "").strip():
            continue
        try:
            meta = ia.get_item(ident).metadata
            lic = (meta.get("licenseurl") or "").strip()
            item = {
                "identifier": ident,
                "licenseurl": lic,
                "mediatype": meta.get("mediatype") or "movies",
            }
            if lic and not source_quality.is_public_domain(item):
                to_remove[ident] = f"非公域许可：{lic}"
            elif is_blocked(ident):
                to_remove[ident] = "blocklist"
        except Exception as exc:  # noqa: BLE001
            log.warning("无法核验 %s：%s", ident, exc)

    removed = remove_assets(list(to_remove.keys()), delete_files=delete_files)

    # 清理 raw / samples 中同名条目
    deleted_raw = 0
    if delete_files:
        for root in (settings.raw_dir, settings.data_dir / "samples"):
            if not root.exists():
                continue
            for ident in removed:
                for p in root.rglob(f"{ident}*"):
                    if p.suffix.lower() == ".mp4" and p.is_file():
                        p.unlink()
                        deleted_raw += 1
                        log.info("已删除 raw/samples：%s", p)

    return {
        "removed": removed,
        "reasons": {k: to_remove[k] for k in removed if k in to_remove},
        "deleted_raw_files": deleted_raw,
        "remaining": len(_read_rows()),
    }


def purge_broken_videos(*, delete_files: bool = True) -> dict[str, Any]:
    """移除 0 字节或 ffprobe 失败的素材库条目。"""
    rows = _read_rows()
    broken: list[str] = []
    for row in rows:
        ident = row.get("asset_id", "")
        p = Path(row.get("local_path") or "")
        if not ident:
            continue
        if not p.exists() or not _video_usable(p):
            broken.append(ident)
    removed = remove_assets(broken, delete_files=delete_files)
    if delete_files:
        for ident in broken:
            if ident not in removed:
                _delete_library_files_for_id(ident)
    return {"removed": removed, "remaining": len(_read_rows())}


def purge_blocklist_only(*, delete_files: bool = True) -> int:
    """快速移除 blocklist 条目（不查 IA），供 build_library 每轮调用。"""
    removed = 0
    for ident in load_blocklist_ids():
        if delete_files:
            removed += _delete_library_files_for_id(ident)
    csv_removed = remove_assets(list(load_blocklist_ids()), delete_files=False)
    return removed + len(csv_removed)


def build_library(
    *,
    config_path: Path | None = None,
    per_query_limit: int | None = None,
    max_total: int | None = None,
    target_total: int | None = None,
    max_per_round: int | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """按 config 检索并下载公域视频到素材库。

    target_total：素材库总条数目标（自动计算本轮最多新增量）。
    max_total：本轮最多新增条数（与 target_total 二选一，target 优先）。
    """
    ensure_library_dirs()
    n = purge_blocklist_only(delete_files=True)
    if n:
        log.info("已清理 blocklist 素材 %d 条", n)
    broken = purge_broken_videos(delete_files=True)
    if broken.get("removed"):
        log.info("已清理损坏/空文件 %d 条", len(broken["removed"]))
    cfg = load_queries_config(config_path)
    per_q = per_query_limit or int(cfg.get("per_query_limit") or 5)
    rows = _read_rows()
    start_total = len(rows)

    if target_total is not None:
        cap = max(0, target_total - start_total)
        if max_per_round is not None:
            cap = min(cap, max_per_round)
        log.info(
            "素材库目标 %d 条，当前 %d 条，本轮最多新增 %d",
            target_total, start_total, cap,
        )
    else:
        cap = max_total or int(cfg.get("max_total") or 50)

    if max_per_round is not None:
        cap = min(cap, max_per_round)

    if cap <= 0:
        log.info("已达目标或无需新增（当前 %d 条）", start_total)
        return {
            "added": 0,
            "skipped": 0,
            "failed": 0,
            "total_in_library": start_total,
            "target_total": target_total,
            "index_csv": str(index_csv_path()),
            "videos_dir": str(videos_dir()),
        }

    added = 0
    skipped = 0
    failed = 0
    have = {r["asset_id"] for r in rows}

    for block in cfg.get("queries", []):
        group = (block.get("group") or "").strip()
        for query in block.get("terms", []):
            q = str(query).strip()
            if not q:
                continue
            log.info("素材库检索 [%s]：%s", group, q)
            try:
                items = search_items(q, rows=min(60, per_q * 6))
            except Exception as exc:  # noqa: BLE001
                log.error("检索失败 %s：%s", q, exc)
                continue
            count = 0
            for item in items:
                if added >= cap:
                    break
                if count >= per_q:
                    break
                ident = item.get("identifier")
                if not ident:
                    continue
                if ident in have and not force:
                    skipped += 1
                    continue
                if is_blocked(ident):
                    skipped += 1
                    continue
                if not source_quality.passes_quality_gate(item):
                    continue
                row = download_item(item, q, group, force=force)
                if row:
                    have.add(ident)
                    added += 1
                    count += 1
                else:
                    failed += 1
            if added >= cap:
                break
        if added >= cap:
            break

    summary = {
        "added": added,
        "skipped": skipped,
        "failed": failed,
        "total_in_library": len(_read_rows()),
        "target_total": target_total,
        "target_remaining": (
            max(0, target_total - len(_read_rows())) if target_total else None
        ),
        "index_csv": str(index_csv_path()),
        "videos_dir": str(videos_dir()),
    }
    log.info(
        "素材库构建完成：新增 %d，跳过 %d，失败 %d，合计 %d 条",
        added, skipped, failed, summary["total_in_library"],
    )
    return summary


def import_paths(
    paths: list[Path],
    *,
    source_group: str = "本地导入",
    source_query: str = "import",
    force: bool = False,
) -> int:
    """将已有 mp4 复制进素材库并写入索引。"""
    imported = 0
    rows = _read_rows()
    for src in paths:
        if not src.exists() or src.suffix.lower() != ".mp4":
            continue
        # 从文件名推断 identifier
        stem = src.stem
        ident = stem.split("__")[0] if "__" in stem else stem[:48]
        if is_blocked(ident):
            _delete_library_files_for_id(ident)
            continue
        dest = _video_dest(ident, src.name)
        if dest.exists() and not force:
            local = dest
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            local = dest
        item = {
            "identifier": ident,
            "title": stem.replace("__", " / "),
            "licenseurl": "",
            "downloads": 0,
        }
        row = _make_row(ident, item, local, source_query, source_group)
        existing = _find_row(rows, ident)
        if existing:
            row["category"] = existing.get("category", "")
            row["scene_type"] = existing.get("scene_type", "")
            row["usable"] = existing.get("usable", "pending") or "pending"
            row["notes"] = existing.get("notes", "")
            row["tagged_at"] = existing.get("tagged_at", "")
            rows = [r for r in rows if r.get("asset_id") != ident]
        rows.append(row)
        imported += 1
    _write_rows(rows)
    return imported


def import_raw_dirs() -> int:
    """导入 data/raw 与 data/samples 下已有 mp4。"""
    roots = [settings.raw_dir, settings.data_dir / "samples"]
    paths: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        paths.extend(sorted(root.rglob("*.mp4")))
    return import_paths(paths, source_group="历史下载", source_query="raw_import")


def list_assets(
    usable: str | None = None,
    category: str | None = None,
) -> list[dict[str, str]]:
    rows = _read_rows()
    if usable:
        rows = [r for r in rows if r.get("usable", "").lower() == usable.lower()]
    if category:
        rows = [r for r in rows if r.get("category", "").lower() == category.lower()]
    return rows


def verify_library(*, repair: bool = False) -> dict[str, Any]:
    """全库校验：索引与文件是否可读；可选强制重下损坏条目。"""
    from pipeline.step1_fetch import _import_ia  # noqa: PLC0415

    rows = _read_rows()
    ok: list[str] = []
    issues: list[dict[str, str]] = []
    indexed_paths: set[Path] = set()

    for row in rows:
        ident = (row.get("asset_id") or "").strip()
        p = Path(row.get("local_path") or "")
        if p.exists():
            indexed_paths.add(p.resolve())
        if not ident:
            continue
        if not p.exists():
            issues.append({"asset_id": ident, "reason": "missing", "path": str(p)})
        elif p.stat().st_size < 1024:
            issues.append(
                {"asset_id": ident, "reason": "empty", "path": str(p), "size": "0"}
            )
        elif not _video_usable(p):
            issues.append(
                {
                    "asset_id": ident,
                    "reason": "ffprobe_fail",
                    "path": str(p),
                    "size": str(p.stat().st_size),
                }
            )
        else:
            ok.append(ident)

    orphans: list[str] = []
    for p in videos_dir().iterdir():
        if not p.is_file():
            continue
        if p.suffix.lower() not in {".mp4", ".mpeg", ".mpg", ".mov", ".webm"}:
            continue
        try:
            if p.resolve() not in indexed_paths:
                orphans.append(p.name)
        except OSError:
            orphans.append(p.name)

    repaired: list[str] = []
    repair_failed: list[str] = []
    if repair and issues:
        ia = _import_ia()
        for issue in issues:
            ident = issue["asset_id"]
            if is_blocked(ident):
                continue
            try:
                meta = dict(ia.get_item(ident).metadata)
                meta["identifier"] = ident
                remove_assets([ident], delete_files=True)
                row = download_item(meta, "verify_repair", "校验修复", force=True)
                if row:
                    repaired.append(ident)
                else:
                    repair_failed.append(ident)
            except Exception as exc:  # noqa: BLE001
                log.warning("修复 %s 失败：%s", ident, exc)
                repair_failed.append(ident)

        # 重跑校验统计
        return verify_library(repair=False)

    report = {
        "total_indexed": len(rows),
        "ok": len(ok),
        "issues": issues,
        "orphan_files": orphans,
        "repaired": repaired,
        "repair_failed": repair_failed,
        "passed": len(issues) == 0 and not orphans,
    }
    report_path = library_root() / "verification_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    log.info(
        "素材库校验：%d OK，%d 问题，%d 孤儿文件",
        len(ok), len(issues), len(orphans),
    )
    return report


def stats() -> dict[str, Any]:
    rows = _read_rows()
    by_usable: dict[str, int] = {}
    by_group: dict[str, int] = {}
    total_mb = 0.0
    for r in rows:
        u = r.get("usable") or "pending"
        by_usable[u] = by_usable.get(u, 0) + 1
        g = r.get("source_group") or "?"
        by_group[g] = by_group.get(g, 0) + 1
        try:
            total_mb += float(r.get("file_size_mb") or 0)
        except ValueError:
            pass
    return {
        "total": len(rows),
        "by_usable": by_usable,
        "by_source_group": by_group,
        "total_size_mb": round(total_mb, 1),
        "index_csv": str(index_csv_path()),
        "videos_dir": str(videos_dir()),
    }


def format_table(rows: list[dict[str, str]], limit: int = 50) -> str:
    if not rows:
        return "（素材库为空。运行 python main.py --build-library）"
    header = (
        f"{'ID':<28} {'USABLE':<8} {'DUR':<6} {'MB':<6} "
        f"{'GROUP':<12} {'CATEGORY':<10} TITLE"
    )
    lines = [header, "-" * min(120, len(header) + 40)]
    for r in rows[:limit]:
        title = (r.get("title") or "")[:36]
        lines.append(
            f"{r.get('asset_id', ''):<28} {r.get('usable', ''):<8} "
            f"{r.get('duration_sec', ''):<6} {r.get('file_size_mb', ''):<6} "
            f"{(r.get('source_group') or '')[:12]:<12} "
            f"{(r.get('category') or '')[:10]:<10} {title}"
        )
    if len(rows) > limit:
        lines.append(f"... 还有 {len(rows) - limit} 条，见 {index_csv_path()}")
    return "\n".join(lines)
