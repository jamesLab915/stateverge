"""WHAT ROUTE SHOULD WE MAKE NEXT? From footage + real/unknown signals only."""

from __future__ import annotations

import hashlib
from typing import Any

from driving_intelligence.opportunity.route_ranker import rank
from driving_intelligence.opportunity.trend_collector import (
    collect_channel_signal,
    collect_search_signal,
    collect_seasonality,
    collect_youtube_signal,
)
from driving_intelligence.schemas import RouteOpportunity, UNKNOWN


def build_opportunities(
    routes: list[dict[str, Any]],
    videos: list[dict[str, Any]],
    scenes_by_video: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    yt = collect_youtube_signal()
    search = collect_search_signal()
    season = collect_seasonality()
    channel = collect_channel_signal()
    views_by_path = {
        str(it.get("path")): it
        for it in (yt.get("items") or [])
        if it.get("path")
    }

    cands: list[dict[str, Any]] = []
    for rt in routes:
        vid = rt.get("video_id")
        vmeta = next((v for v in videos if v.get("video_id") == vid), {})
        scenes = scenes_by_video.get(vid) or []
        path = str(vmeta.get("source_path") or rt.get("source_path") or "")
        hist = views_by_path.get(path)
        labels = [s.get("from_location") for s in (rt.get("segments") or []) if s.get("from_location") and s.get("from_location") != UNKNOWN]
        start = labels[0] if labels else UNKNOWN
        end = labels[-1] if labels else UNKNOWN
        uniq = list(dict.fromkeys(labels))
        name = " → ".join(uniq[:4]) if uniq else f"drive_{vid[:8]}"

        dur = float(vmeta.get("duration") or 0)
        qualities = [float(s.get("visual_quality") or 0) for s in scenes if s.get("visual_quality") is not None]
        qmean = sum(qualities) / len(qualities) if qualities else 50.0
        gps_ok = str(rt.get("gps_status") or "") not in ("NO_GPS", "", "None")
        poi_n = sum(len(s.get("poi_ids") or []) for s in scenes)
        known_pct = float(rt.get("known_pct") or 0)
        usable = sum(float(s.get("duration") or 0) for s in scenes if float(s.get("visual_quality") or 0) >= 35)

        # scores 0-100, explainable
        footage_avail = min(100.0, dur / 18.0)  # 30 min → ~100
        footage_q = qmean
        visual = qmean
        tourism = min(100.0, 40 + poi_n * 12 + known_pct * 0.3)
        novelty = 55.0 if not hist else 35.0
        channel_fit = 70.0
        historic = None
        yt_demand = {"kind": "UNKNOWN", "views_7d": None, "note": "no views_7d for this source"}
        if hist and hist.get("views_7d") is not None:
            yt_demand = {"kind": "REAL_SIGNAL", "views_7d": hist["views_7d"], "sku_score": hist.get("score")}
            historic = {"views_7d": hist["views_7d"], "kind": "REAL_SIGNAL"}
            channel_fit = min(100.0, 55 + min(40, float(hist["views_7d"]) / 20.0))

        route_score = (
            0.28 * footage_avail
            + 0.22 * footage_q
            + 0.12 * visual
            + 0.10 * tourism
            + 0.10 * novelty
            + 0.12 * channel_fit
            + 0.06 * (80.0 if gps_ok else 40.0)
        )
        why = []
        why.append(f"source_duration={round(dur,1)}s usable~{round(usable,1)}s")
        why.append(f"gps={rt.get('gps_status')} known_pct={known_pct}")
        why.append(f"mean_quality={round(qmean,1)} poi_matches={poi_n}")
        if yt_demand.get("views_7d") is not None:
            why.append(f"channel_views_7d={yt_demand['views_7d']} (REAL_SIGNAL)")
        else:
            why.append("youtube_demand=UNKNOWN")
        why.append(f"search_demand={search.get('kind')}")

        rec = RouteOpportunity(
            route_candidate_id="opp_" + hashlib.sha1(str(vid).encode()).hexdigest()[:12],
            route_name=name,
            city="New York City" if any("Manhattan" in str(x) or "Brooklyn" in str(x) for x in uniq) else None,
            start_location=start,
            end_location=end,
            waypoints=uniq,
            youtube_demand=yt_demand,
            search_demand={"kind": search.get("kind"), "reason": search.get("reason")},
            tourism_value=round(tourism / 100.0, 3),
            visual_value=round(visual / 100.0, 3),
            seasonality=season,
            channel_fit=round(channel_fit / 100.0, 3),
            historic_performance=historic,
            footage_availability=round(min(1.0, footage_avail / 100.0), 3),
            footage_quality=round(footage_q / 100.0, 3),
            novelty=round(novelty / 100.0, 3),
            estimated_final_duration=round(min(dur, max(usable, dur * 0.75)), 1),
            route_score=round(route_score, 2),
            why_now="; ".join(why),
            evidence={
                "kind": "HEURISTIC",
                "signals": {
                    "youtube": yt.get("kind"),
                    "search": search.get("kind"),
                    "seasonality": season.get("kind"),
                    "channel": channel.get("kind"),
                },
                "gps_ok": gps_ok,
                "n_scenes": len(scenes),
            },
            recommendation="WATCH",
        ).to_dict()
        rec["video_id"] = vid
        rec["source_path"] = path
        rec["source_duration"] = dur
        rec["usable_duration"] = round(usable, 1)
        rec["channel_signal"] = channel
        cands.append(rec)

    ranked = rank(cands)
    return ranked
