#!/usr/bin/env python3
"""Monthly SEO review for StateVerge NYC — suggestions only, no auto-apply.

Reads the channel videos snapshot (+ optional YouTube Studio CSV export),
compares titles against the NYC SEO config / title template pool / truth
rules, and outputs JSON + Markdown for human approval.

Usage:
  python3 scripts/nyc_auto/monthly_seo_review.py
  python3 scripts/nyc_auto/monthly_seo_review.py --csv ~/Downloads/nyc频道-28天.csv
  python3 scripts/nyc_auto/monthly_seo_review.py --fetch-competitors
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
CONFIG = REPO / "config" / "stateverge_nyc_seo_monthly.json"
DEFAULT_OUT = REPO / "data" / "youtube_nyc_analytics" / "monthly_seo_reviews"

_SCRIPT_DIR = REPO / "scripts" / "nyc_auto"
for p in (REPO / "scripts", _SCRIPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _month_id(d: date | None = None) -> str:
    d = d or date.today()
    return f"{d.year}-{d.month:02d}"


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _parse_float(val: Any) -> float | None:
    if val in (None, ""):
        return None
    s = str(val).strip().replace("%", "")
    try:
        f = float(s)
        return f / 100.0 if f > 1.0 and "%" in str(val) else f
    except ValueError:
        return None


def _parse_int(val: Any) -> int | None:
    if val in (None, ""):
        return None
    try:
        return int(float(str(val).replace(",", "").strip()))
    except ValueError:
        return None


def _norm_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _parse_iso8601_duration_sec(s: str) -> int | None:
    if not s:
        return None
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", s)
    if not m:
        return None
    h, mi, sec = (int(g) if g else 0 for g in m.groups())
    return h * 3600 + mi * 60 + sec


def _load_studio_csv(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return []
        colmap = {_norm_col(c): c for c in reader.fieldnames}

        def pick(*candidates: str) -> str | None:
            for c in candidates:
                k = _norm_col(c)
                if k in colmap:
                    return colmap[k]
            return None

        id_col = pick("video_id", "content", "video", "id")
        title_col = pick("video_title", "title", "name")
        ctr_col = pick("impressions_click_through_rate", "ctr", "clickthroughrate")
        views_col = pick("views", "views28days", "views28d", "externalviews")
        imp_col = pick("impressions", "impressions28days")
        ret_col = pick("average_view_duration_percentage", "retention", "avd")

        for raw in reader:
            vid = str(raw.get(id_col or "", "") or "").strip()
            if id_col and vid.startswith("http"):
                m = re.search(r"(?:v=|/shorts/|youtu.be/)([A-Za-z0-9_-]{6,})", vid)
                vid = m.group(1) if m else vid
            rows.append(
                {
                    "video_id": vid,
                    "title": str(raw.get(title_col or "", "") or "").strip(),
                    "ctr": _parse_float(raw.get(ctr_col)) if ctr_col else None,
                    "views_28d": _parse_int(raw.get(views_col)) if views_col else None,
                    "impressions": _parse_int(raw.get(imp_col)) if imp_col else None,
                    "retention": _parse_float(raw.get(ret_col)) if ret_col else None,
                }
            )
    return [r for r in rows if r.get("video_id")]


def _load_snapshot(path: Path) -> list[dict[str, Any]]:
    data = _load_json(path)
    out: list[dict[str, Any]] = []
    for v in data.get("videos") or []:
        dur = _parse_iso8601_duration_sec(str(v.get("duration") or ""))
        title = str(v.get("title") or "")
        out.append(
            {
                "video_id": str(v.get("id") or ""),
                "title": title,
                "published": v.get("published"),
                "views": _parse_int(v.get("views")),
                "likes": _parse_int(v.get("likes")),
                "comments": _parse_int(v.get("comments")),
                "duration_sec": dur,
                "is_short": bool(dur is not None and dur <= 60) or "#shorts" in title.lower(),
                "ctr": None,
                "views_28d": None,
                "impressions": None,
                "retention": None,
            }
        )
    return out, data.get("fetched_at")


def _merge_rows(base_rows: list[dict], csv_rows: list[dict]) -> list[dict]:
    by_id = {str(r["video_id"]): dict(r) for r in base_rows if r.get("video_id")}
    for row in csv_rows:
        vid = str(row.get("video_id") or "")
        if not vid:
            continue
        base = by_id.get(vid, {"video_id": vid})
        merged = {**base, **{k: v for k, v in row.items() if v not in (None, "")}}
        by_id[vid] = merged
    return list(by_id.values())


# -- content-type classification -------------------------------------------

_FAMILY_KEYWORDS = {
    "ferry": ["ferry", "harbor", "waterfront"],
    "skyline_sequence": ["skyline"],
    "driving_rain": ["rain", "rainy", "wet"],
    "driving_night": ["night", "evening"],
    "driving_day": ["drive", "driving", "pov", "manhattan", "street", "avenue", "downtown", "midtown"],
}


def _classify_family(title: str, is_short: bool) -> str:
    t = title.lower()
    if "ferry" in t or "harbor" in t or "waterfront" in t:
        return "shorts.ferry" if is_short else "ferry"
    if "rain" in t or "wet" in t:
        if is_short:
            return "shorts.rain_night"
        return "driving.rain" if ("drive" in t or "driving" in t or "street" in t) else "rain_night.default"
    if "skyline" in t and not is_short:
        return "skyline_sequence.default"
    if "night" in t or "evening" in t:
        return "shorts.driving" if is_short else "driving.night"
    if any(k in t for k in ["drive", "driving", "pov", "manhattan", "street", "avenue", "downtown", "midtown"]):
        return "shorts.driving" if is_short else "driving.day"
    return "shorts.unknown" if is_short else "unknown.default"


def _flatten_templates(tpl_cfg: dict) -> dict[str, list[str]]:
    families: dict[str, list[str]] = {}
    templates = tpl_cfg.get("templates") or {}
    for group, sub in templates.items():
        if not isinstance(sub, dict):
            continue
        for subtype, titles in sub.items():
            if isinstance(titles, list):
                key = f"{group}.{subtype}" if group != "shorts" else f"shorts.{subtype}"
                families[key] = [str(t) for t in titles]
    return families


def _title_has_keyword(title: str, keywords: list[str]) -> bool:
    t = title.lower()
    return any(kw.lower() in t for kw in keywords)


# -- report sections ---------------------------------------------------------


def _duplicate_title_report(rows: list[dict], min_count: int) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    for r in rows:
        t = str(r.get("title") or "")
        if t:
            counts[t] = counts.get(t, 0) + 1
    dupes = [{"title": t, "count": n} for t, n in counts.items() if n >= min_count]
    dupes.sort(key=lambda x: x["count"], reverse=True)
    return dupes


def _channel_suggestions(rows: list[dict], cfg: dict, dupes: list[dict]) -> list[dict[str, str]]:
    suggestions: list[dict[str, str]] = []
    total = len(rows)
    if total:
        dup_video_count = sum(d["count"] for d in dupes)
        ratio = dup_video_count / total
        if dupes and ratio >= 0.3:
            top = ", ".join(f"「{d['title']}」×{d['count']}" for d in dupes[:5])
            suggestions.append(
                {
                    "area": "duplicate_titles",
                    "action": (
                        f"约 {ratio:.0%} 的视频标题来自少数几个通用模板，重复度过高会削弱搜索差异化，"
                        f"建议为重复标题轮换到同类别下的其他模板变体，或改进内容分类减少落入 unknown 桶的比例"
                    ),
                    "examples": top,
                }
            )
        primary = cfg.get("seo_primary") or []
        with_kw = sum(1 for r in rows if _title_has_keyword(str(r.get("title") or ""), primary))
        coverage = with_kw / total
        if coverage < 0.5:
            suggestions.append(
                {
                    "area": "keyword_coverage",
                    "action": (
                        f"仅 {coverage:.0%} 的视频标题含主搜索意图词（{', '.join(primary[:4])}...），"
                        f"建议新标题优先覆盖 seo_primary 列表中的词，而不是纯通用描述"
                    ),
                }
            )
    avoid = cfg.get("seo_avoid") or []
    hits = [r for r in rows if _title_has_keyword(str(r.get("title") or ""), avoid)]
    if hits:
        suggestions.append(
            {
                "area": "forbidden_tokens",
                "action": f"{len(hits)} 支视频标题里出现了应避免的词/文件名残留，建议清理",
                "examples": ", ".join(str(r.get("title")) for r in hits[:5]),
            }
        )
    return suggestions


def _suggest_title_for_row(row: dict, families: dict[str, list[str]], used_titles: set[str]) -> tuple[str, str] | None:
    """Return (family, suggested_title) staying within the SAME evidence family as the current title."""
    title = str(row.get("title") or "")
    is_short = bool(row.get("is_short"))
    family = _classify_family(title, is_short)
    pool = families.get(family)
    if not pool:
        return None
    for candidate in pool:
        if candidate != title and candidate not in used_titles:
            return family, candidate
    return None


def _video_suggestions(rows: list[dict], cfg: dict, families: dict[str, list[str]], dupes: list[dict]) -> tuple[list[dict], list[dict]]:
    thresholds = cfg.get("thresholds") or {}
    ctr_below = float(thresholds.get("ctr_below_suggest_title") or 0.03)
    views_below = int(thresholds.get("views_28d_below_suggest_title") or 200)
    min_imp = int(thresholds.get("min_impressions_for_ctr") or 200)
    dup_min = int(thresholds.get("duplicate_title_min_count") or 3)
    max_tweaks = int(cfg.get("max_video_tweaks_per_month") or 10)
    dup_counts = {d["title"]: d["count"] for d in dupes if d["count"] >= dup_min}
    dupe_titles = set(dup_counts)
    primary = cfg.get("seo_primary") or []

    ranked: list[tuple[int, dict]] = []
    for row in rows:
        score = 0
        title = str(row.get("title") or "")
        ctr, views, imp = row.get("ctr"), row.get("views_28d"), row.get("impressions")
        if ctr is not None and imp is not None and imp >= min_imp and ctr < ctr_below:
            score += 100
        if views is not None and views < views_below:
            score += 50
        if title in dupe_titles:
            score += 30
        if not _title_has_keyword(title, primary):
            score += 10
        ranked.append((score, row))
    ranked.sort(key=lambda x: x[0], reverse=True)

    suggest: list[dict] = []
    ok: list[dict] = []
    used_titles = {str(r.get("title") or "") for r in rows}

    for score, row in ranked:
        if score <= 0 or len(suggest) >= max_tweaks:
            ok.append(row)
            continue
        result = _suggest_title_for_row(row, families, used_titles)
        if not result:
            ok.append(row)
            continue
        family, proposed = result
        used_titles.add(proposed)
        title = str(row.get("title") or "")
        reasons = []
        if row.get("ctr") is not None and row.get("ctr") < ctr_below:
            reasons.append(f"CTR {row.get('ctr'):.1%} 偏低")
        if row.get("views_28d") is not None and row.get("views_28d") < views_below:
            reasons.append(f"28天播放 {row.get('views_28d')} 偏低")
        if title in dupe_titles:
            reasons.append(f"标题重复使用 {dup_counts.get(title)} 次")
        if not _title_has_keyword(title, primary):
            reasons.append("标题缺少主搜索意图词")
        suggest.append(
            {
                "video_id": row.get("video_id"),
                "current_title": title,
                "suggested_title": proposed,
                "family": family,
                "reasons": reasons or ["表现偏弱，可考虑微调标题"],
                "priority": "optional",
                "apply": "YouTube Studio 手动改，仅在同一内容类别内更换模板（不新增未证实场景词）",
            }
        )
    return suggest, ok


def _fetch_competitor_titles(cfg: dict, token_path: Path) -> list[dict[str, Any]]:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from youtube_scopes import SCOPES

    if not token_path.is_file():
        return [{"error": f"token missing: {token_path}"}]
    creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)

    out: list[dict[str, Any]] = []
    for comp in cfg.get("competitor_channels") or []:
        cid = str(comp.get("youtube_channel_id") or "").strip()
        label = str(comp.get("label") or cid or "competitor")
        if not cid:
            out.append({"label": label, "skipped": True, "note": comp.get("note") or "未配置 channel ID"})
            continue
        try:
            ch = yt.channels().list(part="contentDetails,snippet", id=cid).execute()
            items = ch.get("items") or []
            if not items:
                out.append({"label": label, "error": "channel_not_found"})
                continue
            uploads = ((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
            titles: list[str] = []
            if uploads:
                resp = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=10).execute()
                for it in resp.get("items") or []:
                    t = str(((it.get("snippet") or {}).get("title")) or "")
                    if t:
                        titles.append(t)
            out.append(
                {
                    "label": label,
                    "channel_id": cid,
                    "channel_title": (items[0].get("snippet") or {}).get("title"),
                    "recent_titles": titles,
                }
            )
        except Exception as exc:  # noqa: BLE001
            out.append({"label": label, "channel_id": cid, "error": str(exc)})
    return out


def _render_markdown(report: dict) -> str:
    lines = [
        "# StateVerge NYC · 月度 SEO 建议",
        "",
        f"- 月份：**{report['month']}**",
        f"- 生成时间：{report['generated_at']}",
        f"- 快照抓取时间：{report.get('snapshot_fetched_at') or '未知'}",
        f"- 审核视频数：{report['summary']['videos_reviewed']}",
        "",
        "> ⚠️ **仅建议，不会自动修改 YouTube。** 每月小改即可，且只在同一内容类别内换模板。",
        "",
        "## 1. 本月搜索词核对清单",
        "",
        "在 YouTube 搜索框输入以下词，看联想与前排标题（人工 10 分钟）：",
        "",
    ]
    for kw in report.get("search_keywords_checklist") or []:
        lines.append(f"- `{kw}`")
    lines.extend(["", "## 2. 对标频道标题参考", ""])
    comps = report.get("competitor_samples") or []
    if not comps or all(c.get("skipped") or c.get("error") for c in comps):
        lines.append("_尚未配置 competitor channel ID，或拉取失败。请编辑 `config/stateverge_nyc_seo_monthly.json`._")
    else:
        for c in comps:
            lines.append(f"### {c.get('label')}")
            for t in (c.get("recent_titles") or [])[:8]:
                lines.append(f"- {t}")
            if c.get("error"):
                lines.append(f"- 错误：{c['error']}")
            lines.append("")
    lines.extend(["", "## 3. 频道级发现", ""])
    ch = report.get("channel_suggestions") or []
    if ch:
        for s in ch:
            lines.append(f"- **{s['area']}**：{s['action']}")
            if s.get("examples"):
                lines.append(f"  - 例：{s['examples']}")
    else:
        lines.append("- 暂无必须改动。")
    lines.extend(["", "## 4. 重复标题清单", ""])
    for d in report.get("duplicate_titles") or []:
        lines.append(f"- `{d['title']}` × {d['count']}")
    if not report.get("duplicate_titles"):
        lines.append("- 未发现明显重复。")
    lines.extend(["", f"## 5. 单支视频微调建议（最多 {report.get('max_tweaks', 10)} 支）", ""])
    for s in report.get("video_suggestions") or []:
        lines.append(f"### `{s.get('video_id')}` ({s.get('family')})")
        lines.append(f"- 原因：{'; '.join(s.get('reasons') or [])}")
        lines.append(f"- 当前：{s.get('current_title')}")
        lines.append(f"- 建议：{s.get('suggested_title')}")
        lines.append(f"- 操作：{s.get('apply')}")
        lines.append("")
    if not report.get("video_suggestions"):
        lines.append("- 暂无（需要更多数据，或已用完本月建议同类模板）。")
    lines.extend(["", "## 6. 建议不要动的", ""])
    lines.append(f"- 表现正常/无更好模板可换视频：{report['summary'].get('videos_ok', 0)} 支")
    lines.extend(["", "## 7. 如何应用", ""])
    for note in report.get("apply_notes") or []:
        lines.append(f"- {note}")
    lines.append("")
    return "\n".join(lines)


def build_report(*, cfg: dict, rows: list[dict], snapshot_fetched_at: str | None, competitor_samples: list[dict] | None = None) -> dict[str, Any]:
    tpl_cfg = _load_json(REPO / str(cfg.get("title_templates_path") or ""))
    families = _flatten_templates(tpl_cfg)
    thresholds = cfg.get("thresholds") or {}
    dupes = _duplicate_title_report(rows, int(thresholds.get("duplicate_title_min_count") or 3))
    video_suggestions, ok_rows = _video_suggestions(rows, cfg, families, dupes)

    report = {
        "month": _month_id(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "snapshot_fetched_at": snapshot_fetched_at,
        "channel": cfg.get("channel_title"),
        "youtube_channel_id": cfg.get("youtube_channel_id"),
        "search_keywords_checklist": cfg.get("search_keywords_monthly_check") or [],
        "competitor_title_patterns": cfg.get("competitor_title_patterns") or [],
        "competitor_samples": competitor_samples or [],
        "duplicate_titles": dupes,
        "channel_suggestions": _channel_suggestions(rows, cfg, dupes),
        "video_suggestions": video_suggestions,
        "max_tweaks": cfg.get("max_video_tweaks_per_month"),
        "seo_primary": cfg.get("seo_primary") or [],
        "seo_avoid": cfg.get("seo_avoid") or [],
        "apply_notes": cfg.get("apply_notes") or [],
        "summary": {
            "videos_reviewed": len(rows),
            "videos_ok": len(ok_rows),
            "video_tweaks_suggested": len(video_suggestions),
            "duplicate_title_groups": len(dupes),
        },
    }
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Monthly SEO suggestions for StateVerge NYC")
    ap.add_argument("--csv", type=Path, help="YouTube Studio 导出 CSV（建议选最近 28 天）")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--fetch-competitors", action="store_true", help="用 token 拉取对标频道最近标题")
    ap.add_argument("--token", type=Path, default=REPO / "data" / "youtube" / "token.json")
    args = ap.parse_args()

    if not CONFIG.is_file():
        print(f"Missing config: {CONFIG}", file=sys.stderr)
        return 2

    cfg = _load_json(CONFIG)
    snapshot_path = REPO / str(cfg.get("snapshot_path") or "")
    base_rows, fetched_at = _load_snapshot(snapshot_path)
    csv_rows = _load_studio_csv(args.csv) if args.csv else []
    rows = _merge_rows(base_rows, csv_rows)

    if not rows:
        print(f"No rows found. Check snapshot at {snapshot_path}", file=sys.stderr)
        return 2

    competitor_samples = None
    if args.fetch_competitors:
        competitor_samples = _fetch_competitor_titles(cfg, args.token.expanduser())

    report = build_report(cfg=cfg, rows=rows, snapshot_fetched_at=fetched_at, competitor_samples=competitor_samples)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    month = report["month"]
    json_path = args.out_dir / f"seo_review_{month}.json"
    md_path = args.out_dir / f"seo_review_{month}.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(_render_markdown(report) + "\n", encoding="utf-8")

    print(f"月度 SEO 建议 → {md_path}")
    print(f"  JSON: {json_path}")
    print(f"  视频建议微调: {report['summary']['video_tweaks_suggested']}")
    print(f"  重复标题组: {report['summary']['duplicate_title_groups']}")
    if not args.csv:
        print("  提示: 有 Studio 28天 CSV 后加 --csv 可生成更准的 CTR/播放建议")
    if not args.fetch_competitors:
        print("  提示: 配置对标频道 ID 后加 --fetch-competitors 拉竞品标题")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
