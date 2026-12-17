#!/usr/bin/env python3
"""Monthly SEO review for StateVerge Music 国语 — suggestions only, no auto-apply.

Reads optional YouTube Studio CSV export + publish ledger, compares against
seo config / competitor patterns, outputs JSON + Markdown for human approval.

Usage:
  python3 scripts/music_zh/monthly_seo_review.py
  python3 scripts/music_zh/monthly_seo_review.py --csv ~/Downloads/国语频道-28天.csv
  python3 scripts/music_zh/monthly_seo_review.py --fetch-competitors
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
CONFIG = REPO / "config" / "stateverge_music_zh_seo_monthly.json"
DEFAULT_OUT = REPO / "data" / "youtube_music_zh_analytics" / "monthly_seo_reviews"

_SCRIPT_DIR = REPO / "scripts" / "nyc_auto"
for p in (REPO / "scripts", _SCRIPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _month_id(d: date | None = None) -> str:
    d = d or date.today()
    return f"{d.year}-{d.month:02d}"


def _load_config() -> dict[str, Any]:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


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
            if not vid and title_col:
                vid = str(raw.get(title_col, "")).strip()[:32]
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
    return [r for r in rows if r.get("video_id") or r.get("title")]


def _load_ledger(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    out: list[dict[str, Any]] = []
    for row in (data.get("entries") or {}).values():
        if str(row.get("state")) != "uploaded":
            continue
        vid = str(row.get("youtube_video_id") or "").strip()
        if not vid:
            continue
        out.append(
            {
                "video_id": vid,
                "title": str(row.get("youtube_title") or row.get("song_title") or ""),
                "song_title": str(row.get("song_title") or ""),
                "artist": str(row.get("artist") or row.get("persona") or "James-SV"),
                "playlist_id": str(row.get("playlist_id") or ""),
                "ctr": None,
                "views_28d": None,
                "impressions": None,
                "retention": None,
            }
        )
    return out


def _merge_rows(csv_rows: list[dict], ledger_rows: list[dict]) -> list[dict]:
    by_id: dict[str, dict] = {}
    for row in ledger_rows:
        vid = str(row.get("video_id") or "")
        if vid:
            by_id[vid] = dict(row)
    for row in csv_rows:
        vid = str(row.get("video_id") or "")
        if not vid:
            continue
        base = by_id.get(vid, {"video_id": vid})
        merged = {**base, **{k: v for k, v in row.items() if v not in (None, "")}}
        by_id[vid] = merged
    if by_id:
        return list(by_id.values())
    return csv_rows or ledger_rows


def _title_has_primary_keyword(title: str, keywords: list[str]) -> bool:
    t = title.lower()
    for kw in keywords:
        if kw.lower() in t or kw in title:
            return True
    return False


def _suggest_title(row: dict, cfg: dict) -> str | None:
    song = str(row.get("song_title") or row.get("title") or "").strip()
    if not song:
        return None
    song = re.sub(r"^[「\"']|[」\"']$", "", song)
    artist = str(row.get("artist") or "James-SV")
    pid = str(row.get("playlist_id") or "")
    templates: dict[str, str] = cfg.get("title_templates") or {}
    tpl = templates.get(pid) or templates.get("default") or "「{song_title}」· 国语原创 · {artist}"
    return tpl.format(song_title=song, artist=artist)[:100]


def _channel_suggestions(cfg: dict, profile: dict) -> list[dict[str, str]]:
    suggestions: list[dict[str, str]] = []
    desc = str(profile.get("description") or "")
    primary = cfg.get("seo_primary") or []
    missing = [kw for kw in primary[:6] if kw not in desc]
    if missing:
        suggestions.append(
            {
                "area": "channel_description",
                "action": "在频道描述前 2 行自然加入缺失意图词（不要堆砌）",
                "missing_keywords": ", ".join(missing),
                "file": str(cfg.get("channel_profile_path") or ""),
            }
        )
    kw_line = str(profile.get("keywords") or "")
    if "深夜歌单" not in kw_line and "失眠歌单" not in kw_line:
        suggestions.append(
            {
                "area": "channel_keywords",
                "action": "keywords 字段可补充：深夜歌单, 失眠歌单, 思乡歌单（每月最多改 1 次）",
                "file": str(cfg.get("channel_profile_path") or ""),
            }
        )
    return suggestions


def _playlist_suggestions(cfg: dict, playlists_cfg: dict) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    max_n = int(cfg.get("max_playlist_tweaks_per_month") or 2)
    check_kws = cfg.get("search_keywords_monthly_check") or []
    for pl in (playlists_cfg.get("playlists") or [])[:max_n]:
        title = str(pl.get("youtube_title") or "")
        if not _title_has_primary_keyword(title, check_kws[:4]):
            out.append(
                {
                    "playlist_id": str(pl.get("id") or ""),
                    "current_title": title,
                    "suggestion": "标题前 20 字保留场景，确认是否含「国语情歌/深夜/歌单」等搜索词",
                    "file": str(cfg.get("playlists_config_path") or ""),
                }
            )
    return out


def _video_suggestions(rows: list[dict], cfg: dict) -> tuple[list[dict], list[dict]]:
    thresholds = cfg.get("thresholds") or {}
    ctr_below = float(thresholds.get("ctr_below_suggest_title") or 0.025)
    views_below = int(thresholds.get("views_28d_below_suggest_title") or 100)
    min_imp = int(thresholds.get("min_impressions_for_ctr") or 200)
    max_tweaks = int(cfg.get("max_video_tweaks_per_month") or 10)
    primary = cfg.get("seo_primary") or []

    suggest: list[dict] = []
    ok: list[dict] = []

    ranked: list[tuple[int, dict]] = []
    for row in rows:
        ctr = row.get("ctr")
        views = row.get("views_28d")
        imp = row.get("impressions")
        score = 0
        if ctr is not None and imp is not None and imp >= min_imp and ctr < ctr_below:
            score += 100
        if views is not None and views < views_below:
            score += 50
        if ctr is None and views is None:
            score = 0
        ranked.append((score, row))

    ranked.sort(key=lambda x: x[0], reverse=True)

    for score, row in ranked:
        if score <= 0:
            ok.append(row)
            continue
        if len(suggest) >= max_tweaks:
            ok.append(row)
            continue
        current = str(row.get("title") or "")
        proposed = _suggest_title(row, cfg)
        if proposed and proposed == current:
            ok.append(row)
            continue
        reasons = []
        if row.get("ctr") is not None and row.get("ctr") < ctr_below:
            reasons.append(f"CTR {row.get('ctr'):.1%} 偏低")
        if row.get("views_28d") is not None and row.get("views_28d") < views_below:
            reasons.append(f"28天播放 {row.get('views_28d')} 偏低")
        if not _title_has_primary_keyword(current, primary):
            reasons.append("标题缺少主搜索意图词")
        suggest.append(
            {
                "video_id": row.get("video_id"),
                "current_title": current,
                "suggested_title": proposed,
                "reasons": reasons or ["表现偏弱，可考虑微调标题前 40 字"],
                "priority": "optional",
                "apply": "YouTube Studio 手动改，确认后再发布",
            }
        )

    for score, row in ranked:
        if score <= 0 and row not in ok and row not in [s for s in suggest]:
            ok.append(row)

    return suggest, ok


def _fetch_competitor_titles(cfg: dict, token_path: Path) -> list[dict[str, Any]]:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from youtube_scopes import MUSIC_SCOPES

    if not token_path.is_file():
        return [{"error": f"token missing: {token_path}"}]
    creds = Credentials.from_authorized_user_file(str(token_path), MUSIC_SCOPES)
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
                resp = yt.playlistItems().list(
                    part="snippet", playlistId=uploads, maxResults=10
                ).execute()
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
        f"# StateVerge Music 国语 · 月度 SEO 建议",
        f"",
        f"- 月份：**{report['month']}**",
        f"- 生成时间：{report['generated_at']}",
        f"- 审核视频数：{report['summary']['videos_reviewed']}",
        f"",
        f"> ⚠️ **仅建议，不会自动修改 YouTube。** 每月小改即可。",
        f"",
        f"## 1. 本月搜索词核对清单",
        f"",
        f"在 YouTube 搜索框输入以下词，看联想与前排标题（人工 10 分钟）：",
        f"",
    ]
    for kw in report.get("search_keywords_checklist") or []:
        lines.append(f"- `{kw}`")
    lines.extend(["", "## 2. 对标频道标题参考", ""])
    comps = report.get("competitor_samples") or []
    if not comps or all(c.get("skipped") or c.get("error") for c in comps):
        lines.append("_尚未配置 competitor channel ID，或拉取失败。请编辑 `config/stateverge_music_zh_seo_monthly.json`._")
    else:
        for c in comps:
            lines.append(f"### {c.get('label')}")
            if c.get("recent_titles"):
                for t in c["recent_titles"][:8]:
                    lines.append(f"- {t}")
            elif c.get("error"):
                lines.append(f"- 错误：{c['error']}")
            lines.append("")
    lines.extend(["", "## 3. 频道级微调（最多 1 次/月）", ""])
    ch = report.get("channel_suggestions") or []
    if ch:
        for s in ch:
            lines.append(f"- **{s['area']}**：{s['action']}")
            if s.get("missing_keywords"):
                lines.append(f"  - 可考虑加入：{s['missing_keywords']}")
    else:
        lines.append("- 暂无必须改动。")
    lines.extend(["", "## 4. 歌单微调（最多 2 个/月）", ""])
    for s in report.get("playlist_suggestions") or []:
        lines.append(f"- `{s.get('playlist_id')}`：{s.get('suggestion')}")
        lines.append(f"  - 当前：{s.get('current_title')}")
    if not report.get("playlist_suggestions"):
        lines.append("- 核心歌单标题结构合理，可不动。")
    lines.extend(["", "## 5. 单支视频微调建议（可选，最多 10 支）", ""])
    for s in report.get("video_suggestions") or []:
        lines.append(f"### `{s.get('video_id')}`")
        lines.append(f"- 原因：{'; '.join(s.get('reasons') or [])}")
        lines.append(f"- 当前：{s.get('current_title')}")
        lines.append(f"- 建议：{s.get('suggested_title')}")
        lines.append(f"- 操作：{s.get('apply')}")
        lines.append("")
    if not report.get("video_suggestions"):
        lines.append("- 暂无（需 Studio 28 天 CSV 或数据量仍不足）。")
    lines.extend(["", "## 6. 建议不要动的", ""])
    lines.append(f"- 表现正常视频：{report['summary'].get('videos_ok', 0)} 支")
    lines.extend(["", "## 7. 如何应用", ""])
    for note in report.get("apply_notes") or []:
        lines.append(f"- {note}")
    lines.append("")
    return "\n".join(lines)


def build_report(
    *,
    cfg: dict,
    rows: list[dict],
    competitor_samples: list[dict] | None = None,
) -> dict[str, Any]:
    profile_path = REPO / str(cfg.get("channel_profile_path") or "")
    pl_path = REPO / str(cfg.get("playlists_config_path") or "")
    profile = json.loads(profile_path.read_text(encoding="utf-8")) if profile_path.is_file() else {}
    playlists_cfg = json.loads(pl_path.read_text(encoding="utf-8")) if pl_path.is_file() else {}

    video_suggestions, ok_rows = _video_suggestions(rows, cfg)
    report = {
        "month": _month_id(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "channel": cfg.get("channel_title"),
        "youtube_channel_id": cfg.get("youtube_channel_id"),
        "search_keywords_checklist": cfg.get("search_keywords_monthly_check") or [],
        "competitor_title_patterns": cfg.get("competitor_title_patterns") or [],
        "competitor_samples": competitor_samples or [],
        "channel_suggestions": _channel_suggestions(cfg, profile),
        "playlist_suggestions": _playlist_suggestions(cfg, playlists_cfg),
        "video_suggestions": video_suggestions,
        "seo_primary": cfg.get("seo_primary") or [],
        "seo_avoid": cfg.get("seo_avoid") or [],
        "apply_notes": cfg.get("apply_notes") or [],
        "summary": {
            "videos_reviewed": len(rows),
            "videos_ok": len(ok_rows),
            "video_tweaks_suggested": len(video_suggestions),
            "channel_tweaks_suggested": len(_channel_suggestions(cfg, profile)),
            "playlist_tweaks_suggested": len(_playlist_suggestions(cfg, playlists_cfg)),
        },
    }
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Monthly SEO suggestions for StateVerge Music 国语")
    ap.add_argument("--csv", type=Path, help="YouTube Studio 导出 CSV（建议选最近 28 天）")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    ap.add_argument(
        "--fetch-competitors",
        action="store_true",
        help="用 token 拉取对标频道最近标题（需配置 competitor_channels）",
    )
    ap.add_argument(
        "--token",
        type=Path,
        default=REPO / "data" / "youtube" / "token_music_zh.json",
    )
    args = ap.parse_args()

    if not CONFIG.is_file():
        print(f"Missing config: {CONFIG}", file=sys.stderr)
        return 2

    cfg = _load_config()
    ledger_path = Path(str(cfg.get("ledger_path") or ""))
    csv_rows = _load_studio_csv(args.csv) if args.csv else []
    ledger_rows = _load_ledger(ledger_path)
    rows = _merge_rows(csv_rows, ledger_rows)

    competitor_samples = None
    if args.fetch_competitors:
        competitor_samples = _fetch_competitor_titles(cfg, args.token.expanduser())

    report = build_report(cfg=cfg, rows=rows, competitor_samples=competitor_samples)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    month = report["month"]
    json_path = args.out_dir / f"seo_review_{month}.json"
    md_path = args.out_dir / f"seo_review_{month}.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(_render_markdown(report) + "\n", encoding="utf-8")

    print(f"月度 SEO 建议 → {md_path}")
    print(f"  JSON: {json_path}")
    print(f"  视频建议微调: {report['summary']['video_tweaks_suggested']}")
    print(f"  频道建议: {report['summary']['channel_tweaks_suggested']}")
    print(f"  歌单建议: {report['summary']['playlist_tweaks_suggested']}")
    if not args.csv:
        print("  提示: 有 Studio 数据后加 --csv 可生成更准的单支视频建议")
    if not args.fetch_competitors:
        print("  提示: 配置对标频道 ID 后加 --fetch-competitors 拉竞品标题")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
