"""YouTube trend research for StateVerge music channels (Data API v3)."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from agents.config_loader import CODE_ROOT
from agents.trend_drive.paths import ensure_trend_drive_dirs, trend_drive_paths

RESEARCH_CONFIG = CODE_ROOT / "config" / "trend_drive" / "youtube_research.yaml"
AI_MUSIC_RESEARCH_CONFIG = CODE_ROOT / "config" / "trend_drive" / "youtube_ai_music_research.yaml"
ROUTING_CONFIG = CODE_ROOT / "config" / "trend_drive" / "music_channel_routing.yaml"

_SCRIPTS = CODE_ROOT / "scripts"
_NYC = CODE_ROOT / "scripts" / "nyc_auto"
for p in (_SCRIPTS, _NYC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


@dataclass
class VideoSignal:
    video_id: str
    title: str
    channel_title: str
    published_at: str
    view_count: int
    query: str
    query_group: str
    matched_niches: list[str] = field(default_factory=list)
    pattern_hits: list[str] = field(default_factory=list)
    score: float = 0.0


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _build_youtube(token_path: Path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    if not token_path.is_file():
        raise FileNotFoundError(f"YouTube token missing: {token_path}")
    raw = json.loads(token_path.read_text(encoding="utf-8"))
    scopes = raw.get("scopes") or [
        "https://www.googleapis.com/auth/youtube.readonly",
        "https://www.googleapis.com/auth/youtube.upload",
    ]
    creds = Credentials.from_authorized_user_file(str(token_path), scopes)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _resolve_token_path(rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else CODE_ROOT / p


def search_videos(
    yt,
    query: str,
    *,
    max_results: int = 25,
) -> list[str]:
    resp = (
        yt.search()
        .list(part="id", q=query, type="video", order="viewCount", maxResults=max_results)
        .execute()
    )
    ids: list[str] = []
    for item in resp.get("items") or []:
        vid = ((item.get("id") or {}).get("videoId") or "").strip()
        if vid:
            ids.append(vid)
    return ids


def fetch_video_details(yt, video_ids: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        data = (
            yt.videos()
            .list(part="snippet,statistics", id=",".join(batch))
            .execute()
        )
        out.extend(data.get("items") or [])
    return out


def fetch_channel_titles(yt, channel_id: str, *, max_results: int = 15) -> list[str]:
    ch = yt.channels().list(part="contentDetails,snippet", id=channel_id).execute()
    items = ch.get("items") or []
    if not items:
        return []
    uploads = ((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    if not uploads:
        return []
    resp = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=max_results).execute()
    titles: list[str] = []
    for it in resp.get("items") or []:
        t = str(((it.get("snippet") or {}).get("title")) or "").strip()
        if t:
            titles.append(t)
    return titles


def _match_niches(title: str, niche_keywords: dict[str, list[str]]) -> list[str]:
    t = title.lower()
    hits: list[str] = []
    for niche, kws in niche_keywords.items():
        for kw in kws:
            if kw.lower() in t or kw in title:
                hits.append(niche)
                break
    return hits


def _match_patterns(title: str, rules: list[dict]) -> list[str]:
    hits: list[str] = []
    for rule in rules:
        pat = rule.get("regex") or ""
        if pat and re.search(pat, title):
            hits.append(str(rule.get("id") or pat))
    return hits


def _score_video(
    *,
    view_count: int,
    matched_niches: list[str],
    pattern_hits: list[str],
    min_views: int,
    rules: list[dict],
) -> float:
    if view_count < min_views:
        return 0.0
    rule_weights = {str(r.get("id")): float(r.get("weight") or 1.0) for r in rules}
    pattern_score = sum(rule_weights.get(h, 1.0) for h in pattern_hits)
    niche_score = len(set(matched_niches)) * 2.0
    view_score = min(10.0, (view_count / 100_000) ** 0.5)
    return niche_score + pattern_score + view_score


def collect_signals(
    *,
    token_path: Path | None = None,
    config: dict | None = None,
) -> tuple[list[VideoSignal], dict[str, Any]]:
    cfg = config or load_yaml(RESEARCH_CONFIG)
    routing = load_yaml(ROUTING_CONFIG)
    research_cfg = cfg.get("research") or {}
    max_per_query = int(research_cfg.get("max_results_per_query") or 25)
    max_detail = int(research_cfg.get("max_videos_detail_fetch") or 120)
    min_views = int(research_cfg.get("min_views_threshold") or 5000)

    token = token_path or _resolve_token_path("data/youtube/token_music.json")
    yt = _build_youtube(token)

    queries_map: dict[str, list[str]] = cfg.get("search_queries") or {}
    niche_keywords: dict[str, list[str]] = cfg.get("niche_keywords") or {}
    pattern_rules: list[dict] = cfg.get("title_pattern_rules") or []

    seen_ids: set[str] = set()
    id_to_meta: dict[str, tuple[str, str]] = {}  # id -> (query, group)

    for group, queries in queries_map.items():
        for q in queries:
            try:
                for vid in search_videos(yt, q, max_results=max_per_query):
                    if vid in seen_ids:
                        continue
                    seen_ids.add(vid)
                    id_to_meta[vid] = (q, group)
            except Exception as exc:  # noqa: BLE001
                id_to_meta.setdefault(f"__error__{group}", (str(exc), group))

    video_ids = [v for v in seen_ids if not v.startswith("__error__")][:max_detail]
    details = fetch_video_details(yt, video_ids) if video_ids else []

    signals: list[VideoSignal] = []
    for item in details:
        vid = str(item.get("id") or "")
        snippet = item.get("snippet") or {}
        stats = item.get("statistics") or {}
        title = str(snippet.get("title") or "")
        query, group = id_to_meta.get(vid, ("", ""))
        views = int(stats.get("viewCount") or 0)
        niches = _match_niches(title, niche_keywords)
        patterns = _match_patterns(title, pattern_rules)
        score = _score_video(
            view_count=views,
            matched_niches=niches,
            pattern_hits=patterns,
            min_views=min_views,
            rules=pattern_rules,
        )
        signals.append(
            VideoSignal(
                video_id=vid,
                title=title,
                channel_title=str(snippet.get("channelTitle") or ""),
                published_at=str(snippet.get("publishedAt") or ""),
                view_count=views,
                query=query,
                query_group=group,
                matched_niches=niches,
                pattern_hits=patterns,
                score=score,
            )
        )

    competitor_data: list[dict] = []
    for comp in cfg.get("competitor_channels") or []:
        cid = str(comp.get("youtube_channel_id") or "").strip()
        label = str(comp.get("label") or cid)
        if not cid:
            continue
        try:
            titles = fetch_channel_titles(yt, cid)
            competitor_data.append({"label": label, "channel_id": cid, "recent_titles": titles})
        except Exception as exc:  # noqa: BLE001
            if not comp.get("optional"):
                competitor_data.append({"label": label, "channel_id": cid, "error": str(exc)})

    meta = {
        "queries_run": sum(len(v) for v in queries_map.values()),
        "unique_videos": len(signals),
        "competitors": competitor_data,
        "routing_channels": list((routing.get("channels") or {}).keys()),
    }
    return signals, meta


def aggregate_niche_scores(signals: list[VideoSignal]) -> dict[str, dict[str, Any]]:
    buckets: dict[str, list[VideoSignal]] = defaultdict(list)
    for s in signals:
        if s.score <= 0:
            continue
        if s.matched_niches:
            for n in s.matched_niches:
                buckets[n].append(s)
        else:
            buckets["_unclassified"].append(s)

    out: dict[str, dict[str, Any]] = {}
    for niche, items in buckets.items():
        items_sorted = sorted(items, key=lambda x: x.score, reverse=True)
        titles = [x.title for x in items_sorted[:8]]
        total_views = sum(x.view_count for x in items_sorted)
        out[niche] = {
            "sample_count": len(items_sorted),
            "total_views": total_views,
            "avg_score": round(sum(x.score for x in items_sorted) / max(1, len(items_sorted)), 2),
            "top_titles": titles,
            "top_channels": [c for c, _ in Counter(x.channel_title for x in items_sorted).most_common(5)],
        }
    return dict(sorted(out.items(), key=lambda kv: kv[1]["avg_score"], reverse=True))


def _extract_title_templates(titles: list[str], *, max_templates: int = 4) -> list[str]:
    templates: list[str] = []
    seen: set[str] = set()
    for t in titles:
        # Normalize numbers/duration for reusable template
        tpl = re.sub(r"\b\d+\s*(hours?|hrs?|minutes?|min)\b", "{duration}", t, flags=re.I)
        tpl = re.sub(r"\b\d{4}\b", "", tpl).strip(" ·|-")
        if tpl and tpl not in seen and len(tpl) > 12:
            seen.add(tpl)
            templates.append(tpl[:100])
        if len(templates) >= max_templates:
            break
    return templates


def build_channel_recommendations(
    niche_scores: dict[str, dict[str, Any]],
    *,
    routing: dict | None = None,
) -> dict[str, Any]:
    routing = routing or load_yaml(ROUTING_CONFIG)
    channels_cfg = routing.get("channels") or {}
    recs: dict[str, Any] = {}

    for ch_id, ch in channels_cfg.items():
        niches = ch.get("niches") or []
        matched = {n: niche_scores[n] for n in niches if n in niche_scores}
        if not matched:
            recs[ch_id] = {"label": ch.get("label"), "status": "no_data", "niches": niches}
            continue
        best_niche = max(matched, key=lambda n: matched[n]["avg_score"])
        top_titles = matched[best_niche].get("top_titles") or []
        recs[ch_id] = {
            "label": ch.get("label"),
            "status": "ready",
            "primary_niche": best_niche,
            "niche_scores": matched,
            "suggested_title_templates": _extract_title_templates(top_titles),
            "tag_pool": ch.get("tag_pool") or [],
            "content_class": ch.get("content_class"),
            "token_path": ch.get("token_path"),
        }
    return recs


def render_markdown_report(report: dict[str, Any]) -> str:
    lines = [
        f"# Trend Drive YouTube Research — {report.get('report_id')}",
        "",
        f"Generated: {report.get('generated_at')}",
        "",
        "## Executive Summary",
        "",
    ]
    for line in report.get("executive_summary") or []:
        lines.append(f"- {line}")
    lines.extend(["", "## Niche Rankings", ""])
    for niche, data in (report.get("niche_scores") or {}).items():
        lines.append(f"### {niche}")
        lines.append(f"- Samples: {data.get('sample_count')} | Avg score: {data.get('avg_score')} | Views: {data.get('total_views'):,}")
        for t in (data.get("top_titles") or [])[:3]:
            lines.append(f"  - {t}")
        lines.append("")

    lines.extend(["## Channel Routing", ""])
    for ch_id, rec in (report.get("channel_recommendations") or {}).items():
        lines.append(f"### {rec.get('label')} (`{ch_id}`)")
        lines.append(f"- Primary niche: **{rec.get('primary_niche', '—')}** | Status: {rec.get('status')}")
        for tpl in (rec.get("suggested_title_templates") or [])[:2]:
            lines.append(f"  - Title template: `{tpl}`")
        lines.append("")

    lines.extend(["## Top Performing Titles (all niches)", ""])
    for row in (report.get("top_signals") or [])[:15]:
        lines.append(f"- [{row.get('view_count'):,} views] {row.get('title')} — _{row.get('channel_title')}_")
    return "\n".join(lines) + "\n"


def run_research(
    *,
    token_path: Path | None = None,
    config_path: Path | None = None,
    latest_name: str = "latest_research.json",
    report_prefix: str = "youtube_research",
) -> dict[str, Any]:
    ensure_trend_drive_dirs()
    paths = trend_drive_paths()
    cfg_path = config_path or RESEARCH_CONFIG
    cfg = load_yaml(cfg_path)
    signals, meta = collect_signals(token_path=token_path, config=cfg)
    signals_sorted = sorted(signals, key=lambda s: s.score, reverse=True)
    niche_scores = aggregate_niche_scores(signals_sorted)
    channel_recs = build_channel_recommendations(niche_scores)

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_id = f"{report_prefix}_{ts}"
    top_signals = [
        {
            "video_id": s.video_id,
            "title": s.title,
            "channel_title": s.channel_title,
            "view_count": s.view_count,
            "score": round(s.score, 2),
            "niches": s.matched_niches,
        }
        for s in signals_sorted[:30]
        if s.score > 0
    ]

    executive = []
    if niche_scores:
        top3 = list(niche_scores.keys())[:3]
        executive.append(f"Top niches by score: {', '.join(top3)}")
    executive.append(f"Analyzed {len(signals)} unique videos from {meta.get('queries_run', 0)} search queries")
    ready_channels = [k for k, v in channel_recs.items() if v.get("status") == "ready"]
    executive.append(f"Channels with actionable data: {', '.join(ready_channels)}")

    report: dict[str, Any] = {
        "version": cfg.get("version"),
        "report_id": report_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "executive_summary": executive,
        "meta": meta,
        "niche_scores": niche_scores,
        "channel_recommendations": channel_recs,
        "top_signals": top_signals,
        "signals_count": len(signals),
    }

    out_dir = paths["research"] / (cfg.get("research") or {}).get("output_subdir", "reports")
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{report_id}.json"
    md_path = out_dir / f"{report_id}.md"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown_report(report), encoding="utf-8")

    latest = paths["research"] / latest_name
    latest.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report["_paths"] = {"json": str(json_path), "markdown": str(md_path), "latest": str(latest)}
    return report


def run_ai_music_research(*, token_path: Path | None = None) -> dict[str, Any]:
    """Independent YouTube research focused on AI-generated music niches."""
    return run_research(
        token_path=token_path,
        config_path=AI_MUSIC_RESEARCH_CONFIG,
        latest_name="latest_ai_music_research.json",
        report_prefix="youtube_ai_music_research",
    )
