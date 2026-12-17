"""Deduplicate evidence into EVIDENCE_CLUSTERs."""

from __future__ import annotations

from typing import Any

from stateverge_super_agent.intelligence.utils import new_id, normalize_url, title_similarity


def build_clusters(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    clusters: list[dict[str, Any]] = []
    for ev in evidence:
        if ev.get("fetch_status") != "OK":
            continue
        url = normalize_url(ev.get("url") or "")
        placed = False
        for cluster in clusters:
            same_url = url and url in cluster["urls"]
            same_hash = ev.get("raw_text_hash") and ev["raw_text_hash"] in cluster["content_hashes"]
            org_match = (ev.get("organization") or "") == (cluster.get("organization") or "")
            sim = title_similarity(ev.get("title") or "", cluster.get("canonical_title") or "")
            if same_url or same_hash or (org_match and sim >= 0.55):
                cluster["evidence_ids"].append(ev["evidence_id"])
                cluster["members"].append(ev)
                if url:
                    cluster["urls"].add(url)
                if ev.get("raw_text_hash"):
                    cluster["content_hashes"].add(ev["raw_text_hash"])
                if ev.get("primary_source"):
                    cluster["primary_evidence_ids"].append(ev["evidence_id"])
                else:
                    cluster["secondary_evidence_ids"].append(ev["evidence_id"])
                cluster["title_similarity_hits"] = cluster.get("title_similarity_hits", 0) + (1 if sim >= 0.55 else 0)
                placed = True
                break
        if placed:
            continue
        clusters.append(
            {
                "cluster_id": new_id("cl"),
                "canonical_title": ev.get("title") or "",
                "organization": ev.get("organization"),
                "event_hint": ev.get("title") or "",
                "evidence_ids": [ev["evidence_id"]],
                "primary_evidence_ids": [ev["evidence_id"]] if ev.get("primary_source") else [],
                "secondary_evidence_ids": [] if ev.get("primary_source") else [ev["evidence_id"]],
                "members": [ev],
                "urls": {url} if url else set(),
                "content_hashes": {ev["raw_text_hash"]} if ev.get("raw_text_hash") else set(),
                "lineage_id": ev.get("lineage_id") or new_id("lin"),
            }
        )

    # serialize sets
    out = []
    for c in clusters:
        out.append(
            {
                **{k: v for k, v in c.items() if k not in {"urls", "content_hashes", "members"}},
                "urls": sorted(c["urls"]),
                "content_hashes": sorted(c["content_hashes"]),
                "member_count": len(c["evidence_ids"]),
                "categories": sorted(
                    {
                        cat
                        for m in c["members"]
                        for cat in (m.get("categories") or ([m.get("category")] if m.get("category") else []))
                        if cat
                    }
                ),
                "published_at": next((m.get("published_at") for m in c["members"] if m.get("published_at")), None),
                "observed_at": next((m.get("observed_at") for m in c["members"] if m.get("observed_at")), None),
                "excerpts": [m.get("relevant_excerpt") or "" for m in c["members"][:3]],
                "titles": [m.get("title") for m in c["members"]],
            }
        )
    return out
