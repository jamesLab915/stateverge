"""Natural-language scene search: metadata filter + embedding cosine."""

from __future__ import annotations

from typing import Any

from driving_intelligence.backends import cosine, embed_scene


def search_scenes(query: str, scenes: list[dict[str, Any]], *, limit: int = 12) -> list[dict[str, Any]]:
    q = query.lower().strip()
    q_scene = {
        "scene_id": "query",
        "scene_description": query,
        "ocr_text": [query],
        "landmarks": [query],
        "road_name": query,
        "rain": "rain" in q,
        "day_night": "night" if "night" in q else ("sunset" if "sunset" in q else None),
        "bridge": "bridge" if "bridge" in q else None,
        "tunnel": "tunnel" if "tunnel" in q else None,
        "visual_quality": 50,
        "interestingness_score": 0.5,
    }
    qv = embed_scene(q_scene)["vector"]
    hits: list[dict[str, Any]] = []
    for sc in scenes:
        blob = " ".join(
            [
                str(sc.get("scene_description") or ""),
                str(sc.get("road_name") or ""),
                str(sc.get("borough") or ""),
                str(sc.get("neighborhood") or ""),
                " ".join(sc.get("landmarks") or []),
                " ".join(sc.get("ocr_text") or []),
                str(sc.get("bridge") or ""),
                str(sc.get("tunnel") or ""),
                str(sc.get("day_night") or ""),
                "rain" if sc.get("rain") else "",
            ]
        ).lower()
        meta = 1.0 if q and q in blob else 0.0
        for tok in q.replace(",", " ").split():
            if len(tok) > 2 and tok in blob:
                meta = max(meta, 0.55)
        ev = embed_scene(sc)
        sim = cosine(qv, ev.get("vector") or [])
        score = 0.55 * meta + 0.45 * max(0.0, sim)
        if score < 0.12:
            continue
        hits.append({
            "scene_id": sc.get("scene_id"),
            "video": sc.get("source_path"),
            "video_id": sc.get("video_id"),
            "timestamps": [sc.get("start_time"), sc.get("end_time")],
            "route": sc.get("route_id") or sc.get("road_name"),
            "quality": sc.get("visual_quality"),
            "reason": "metadata+embedding",
            "score": round(score, 4),
        })
    hits.sort(key=lambda x: -x["score"])
    return hits[:limit]
