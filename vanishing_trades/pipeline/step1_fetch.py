"""Step 1 —— 从 Internet Archive 下载公共领域素材。

用 archive.org 的检索 API 找到与职业相关、且授权宽松（public domain /
Creative Commons）的影片，下载若干个视频文件到 data/raw/<trade>/。

archive_queries 优先来自 trades_catalog.json；支持多 query 合并去重检索。
"""

from __future__ import annotations

from pathlib import Path

from config import settings
from pipeline import source_quality
from pipeline.log import get_logger

log = get_logger("step1_fetch")

# 只接受这些视频扩展名（archive.org 上同一条目常有多种格式）
_VIDEO_EXTS = (".mp4", ".mpeg", ".mpg", ".m4v", ".mov", ".ogv", ".webm")
# archive.org 低码率衍生文件（画面糊、像幻灯片）
_LOW_BITRATE_HINTS = ("512kb", "256kb", "128kb", "64kb")
_MIN_VIDEO_BYTES = 8 * 1024 * 1024  # 8MB，避免极小预览片
# 素材库单文件上限（避免 3GB+ 巨文件拖死整轮补库）
_MAX_LIBRARY_FILE_BYTES = 800 * 1024 * 1024  # 800MB


def _import_ia():
    try:
        import internetarchive as ia  # type: ignore
    except ImportError as exc:  # pragma: no cover - 依赖缺失时给清晰提示
        raise RuntimeError(
            "缺少 internetarchive 库，请先 `pip install -r requirements.txt`"
        ) from exc
    return ia


def search_items(query: str, rows: int | None = None) -> list[dict]:
    """检索 mediatype:movies 的条目，返回元数据列表。"""
    ia = _import_ia()
    row_count = rows or settings.ia_max_results
    expr = f"({query}) AND mediatype:movies AND licenseurl:*publicdomain*"
    log.info("检索 archive.org: %s", expr)
    results = ia.search_items(
        expr,
        fields=list(settings.ia_search_fields),
        params={"rows": row_count, "sort": "downloads desc"},
    )
    return list(results)


def search_items_multi(
    queries: list[str],
    rows_per_query: int | None = None,
    relevance_terms: list[str] | None = None,
) -> list[dict]:
    """多 query 合并检索，按主题相关度 + 质量评分排序。"""
    per_query = rows_per_query or settings.ia_max_results
    terms = list(
        dict.fromkeys(
            [t.strip() for t in (relevance_terms or []) if t and t.strip()]
            + [q.strip() for q in queries if q and q.strip()]
        )
    )
    seen: set[str] = set()
    merged: list[dict] = []
    for query in queries:
        q = query.strip()
        if not q:
            continue
        for item in search_items(q, rows=per_query):
            ident = item.get("identifier")
            if not ident or ident in seen:
                continue
            seen.add(ident)
            merged.append(item)
    merged.sort(
        key=lambda item: (
            source_quality.relevance_score(item, terms),
            source_quality.score_item(item),
        ),
        reverse=True,
    )
    return merged


def _pick_video_file(
    files: list[dict],
    *,
    max_bytes: int | None = None,
    allow_derivative_names: bool = False,
) -> dict | None:
    """挑合适的视频文件：优先清晰 mp4，避开 512kb 低清衍生版（素材库可放宽）。"""
    candidates = [
        f
        for f in files
        if Path(f.get("name", "")).suffix.lower() in _VIDEO_EXTS
    ]
    if not candidates:
        return None

    def is_low_bitrate(f: dict) -> bool:
        name = f.get("name", "").lower()
        return any(h in name for h in _LOW_BITRATE_HINTS)

    if allow_derivative_names:
        pool = list(candidates)
    else:
        pool = [f for f in candidates if not is_low_bitrate(f)]
        if not pool:
            pool = candidates

    if max_bytes is not None:
        under = [
            f for f in pool
            if _MIN_VIDEO_BYTES <= int(f.get("size", 0) or 0) <= max_bytes
        ]
        if under:
            pool = under
        else:
            small = [f for f in pool if int(f.get("size", 0) or 0) <= max_bytes]
            if small:
                pool = small
            else:
                log.warning(
                    "无 <=%dMB 的视频文件，跳过（最大 %dMB）",
                    max_bytes // (1024 * 1024),
                    max(int(f.get("size", 0) or 0) for f in pool) // (1024 * 1024),
                )
                return None

    sized = [
        f for f in pool
        if int(f.get("size", 0) or 0) >= _MIN_VIDEO_BYTES and not is_low_bitrate(f)
    ]
    pick_pool = sized if sized else pool

    def sort_key(f: dict):
        name = f.get("name", "").lower()
        is_mp4 = name.endswith(".mp4")
        size = int(f.get("size", 0) or 0)
        capped = min(size, 1_500_000_000)
        return (not is_mp4, -capped)

    pick_pool.sort(key=sort_key)
    return pick_pool[0]


def _fill_from_asset_library(
    trade: str,
    dest: Path,
    queries: list[str],
    max_clips: int,
) -> list[Path]:
    """从本地素材库按 GPT 内容分析 + source_query 关键词匹配视频，硬链接/复制到 dest。

    优先使用 gpt_topics / gpt_summary 做语义匹配（GPT 分析过的视频）；
    回退到 source_query 关键词匹配（旧式索引）。
    只在 dest 不足 max_clips 时补充，不覆盖已有文件。
    返回所有来自库的文件路径列表。
    """
    import csv as _csv

    lib_csv = settings.asset_library_dir / "asset_library.csv"
    if not lib_csv.exists():
        return []

    # 把所有 queries + trade 名称拆成小写词集合
    needle_words: set[str] = set()
    for q in queries + [trade.replace("_", " ")]:
        needle_words.update(w.lower() for w in q.split() if len(w) > 2)

    # 补充中文关键词（从 trades_catalog.json 的 title_zh）
    # 中文文本无空格，用 title_zh 整体 + 2~3字 n-gram 做子串匹配
    try:
        import json as _json
        _catalog_path = settings.ROOT_DIR / "data" / "trades" / "trades_catalog.json"
        if _catalog_path.exists():
            _cat = _json.loads(_catalog_path.read_text(encoding="utf-8"))
            for _t in _cat.get("trades", []):
                if _t.get("trade") == trade:
                    _zh_title = (_t.get("title_zh") or "").strip()
                    if _zh_title:
                        needle_words.add(_zh_title)  # 整体（如"送冰人"）
                        # 2-char bigrams，覆盖核心词（如"接线"、"送冰"）
                        for _i in range(len(_zh_title) - 1):
                            needle_words.add(_zh_title[_i:_i + 2])
                    break
    except Exception:
        pass

    try:
        with lib_csv.open(newline="", encoding="utf-8-sig") as f:
            rows = list(_csv.DictReader(f))
    except Exception as exc:
        log.warning("读取素材库 CSV 失败：%s", exc)
        return []

    def _content_score(row: dict) -> int:
        """GPT 分析内容命中分（仅用 gpt_topics + gpt_summary；source_query 不参与匹配）。"""
        blob = " ".join([
            row.get("gpt_topics") or "",
            row.get("gpt_summary") or "",
        ]).lower()
        return sum(1 for w in needle_words if w in blob)

    # vanishing_trade 分类命中≥1 即可；其他分类要求≥2 防止噪词蹭分
    usable_rows = [
        r for r in rows
        if (r.get("usable") or "pending") != "no"
        and (r.get("local_path") or "").strip()
        and (
            (_content_score(r) >= 1 and r.get("category") == "vanishing_trade")
            or _content_score(r) >= 2
        )
    ]

    def _sort_key(row: dict) -> tuple:
        is_vt = 1 if row.get("category") == "vanishing_trade" else 0
        score = _content_score(row)
        return (is_vt, score)

    usable_rows.sort(key=_sort_key, reverse=True)

    filled: list[Path] = []
    for row in usable_rows:
        if len(filled) >= max_clips:
            break
        src = Path(row["local_path"].strip())
        if not src.exists():
            # 尝试相对于 asset_library_dir/videos/
            alt = settings.asset_library_dir / "videos" / src.name
            if alt.exists():
                src = alt
            else:
                continue
        dst = dest / f"lib__{src.name}"
        if dst.exists():
            filled.append(dst)
            continue
        try:
            # 优先硬链接（同卷），失败则复制
            try:
                dst.hardlink_to(src)
            except OSError:
                import shutil as _shutil
                _shutil.copy2(src, dst)
            filled.append(dst)
            log.info("素材库命中 [cat=%s score=%d] → %s", row.get("category","?"), _content_score(row), src.name)
        except Exception as exc:
            log.warning("无法链接库素材 %s：%s", src.name, exc)

    if filled:
        log.info("素材库补充 %d 条到 %s（queries=%s）", len(filled), trade, queries[:2])
    return filled


def _resolve_queries(
    trade: str,
    ia_query: str | None,
    archive_queries: list[str] | None,
) -> list[str]:
    queries = [q.strip() for q in (archive_queries or []) if q and q.strip()]
    if not queries and ia_query:
        queries = [ia_query.strip()]
    if not queries:
        queries = [trade.replace("_", " ")]
    return queries


def show_source_candidates(
    trade: str,
    ia_query: str | None = None,
    archive_queries: list[str] | None = None,
    keywords: list[str] | None = None,
    *,
    limit: int = 20,
    rows_per_query: int | None = None,
) -> list[dict]:
    """仅检索并评分 IA 素材，不下载。返回合并后的条目列表。"""
    queries = _resolve_queries(trade, ia_query, archive_queries)
    terms = list(
        dict.fromkeys(
            [k.strip() for k in (keywords or []) if k and k.strip()]
            + queries
        )
    )
    log.info("探路检索（不下载）：%s", queries)
    items = search_items_multi(queries, rows_per_query=rows_per_query, relevance_terms=terms)
    return items[:limit] if limit > 0 else items


def run(
    trade: str,
    ia_query: str | None = None,
    max_clips: int = 4,
    force: bool = False,
    archive_queries: list[str] | None = None,
    keywords: list[str] | None = None,
    strict_relevance: bool = True,
) -> list[Path]:
    """下载素材，返回本地视频文件路径列表。

    strict_relevance=False（历史往事模式）：仅要求公域 + 质量，不强制主题字面匹配。
    """
    ia = _import_ia()
    dest = settings.raw_dir_for(trade)
    dest.mkdir(parents=True, exist_ok=True)

    existing = sorted(
        p for p in dest.glob("*") if p.suffix.lower() in _VIDEO_EXTS
    )
    if existing and not force:
        log.info("已有 %d 个素材，跳过下载（--force 可重下）", len(existing))
        return existing

    queries = _resolve_queries(trade, ia_query, archive_queries)
    terms = list(
        dict.fromkeys(
            [k.strip() for k in (keywords or []) if k and k.strip()]
            + queries
        )
    )

    # 优先从本地素材库补充，减少网络下载
    lib_clips = _fill_from_asset_library(trade, dest, queries + (keywords or []), max_clips)
    if len(lib_clips) >= max_clips:
        log.info("本地素材库已满足 %d 条，跳过 archive.org 下载", max_clips)
        return lib_clips[:max_clips]

    log.info("archive 检索词：%s（strict_relevance=%s）", queries, strict_relevance)
    items = search_items_multi(queries, relevance_terms=terms)

    def _passes(item: dict) -> bool:
        if strict_relevance:
            return source_quality.passes_fetch_gate(item, terms)
        return source_quality.passes_quality_gate(item)

    downloaded: list[Path] = list(lib_clips)
    for item in items:
        if len(downloaded) >= max_clips:
            break
        rel = source_quality.relevance_score(item, terms)
        if not _passes(item):
            log.debug(
                "跳过素材 %s (relevance=%d, score=%.1f, title=%s)",
                item.get("identifier"),
                rel,
                source_quality.score_item(item),
                (item.get("title") or "")[:40],
            )
            continue

        identifier = item["identifier"]
        try:
            ia_item = ia.get_item(identifier)
            files = [f.__dict__ if hasattr(f, "__dict__") else dict(f) for f in ia_item.files]
        except Exception as exc:  # noqa: BLE001 - 单条失败不应中断整体
            log.warning("读取条目 %s 失败：%s", identifier, exc)
            continue

        chosen = _pick_video_file(files)
        if not chosen:
            continue

        fname = chosen["name"]
        target = dest / f"{identifier}__{Path(fname).name}"
        if target.exists() and not force:
            downloaded.append(target)
            continue

        log.info("下载 %s / %s（relevance=%d, title=%s）", identifier, fname, rel, (item.get("title") or "")[:50])
        try:
            ia.download(
                identifier,
                files=[fname],
                destdir=str(dest),
                no_directory=True,
                ignore_existing=not force,
                retries=2,
            )
            src = dest / Path(fname).name
            if src.exists():
                src.rename(target)
                downloaded.append(target)
        except Exception as exc:  # noqa: BLE001
            log.warning("下载 %s 失败：%s", identifier, exc)
            continue

    if not downloaded:
        raise RuntimeError(
            f"未能为 '{trade}' (queries={queries!r}) 下载到任何素材，"
            "请换 archive_queries 关键词试试。"
        )

    if len(downloaded) < max_clips and strict_relevance:
        log.info("相关素材仅 %d 段，尝试放宽相关度补足…", len(downloaded))
        have_ids = {Path(p).name.split("__")[0] for p in downloaded}
        for item in items:
            if len(downloaded) >= max_clips:
                break
            ident = item.get("identifier")
            if not ident or ident in have_ids:
                continue
            if not source_quality.passes_quality_gate(item):
                continue
            try:
                ia_item = ia.get_item(ident)
                files = [f.__dict__ if hasattr(f, "__dict__") else dict(f) for f in ia_item.files]
            except Exception as exc:  # noqa: BLE001
                log.warning("读取条目 %s 失败：%s", ident, exc)
                continue
            chosen = _pick_video_file(files)
            if not chosen:
                continue
            fname = chosen["name"]
            target = dest / f"{ident}__{Path(fname).name}"
            log.info("放宽下载 %s / %s", ident, fname)
            try:
                ia.download(
                    ident,
                    files=[fname],
                    destdir=str(dest),
                    no_directory=True,
                    ignore_existing=not force,
                    retries=2,
                )
                src = dest / Path(fname).name
                if src.exists():
                    src.rename(target)
                    downloaded.append(target)
                    have_ids.add(ident)
            except Exception as exc:  # noqa: BLE001
                log.warning("下载 %s 失败：%s", ident, exc)

    log.info("共下载 %d 个素材到 %s", len(downloaded), dest)
    return downloaded
