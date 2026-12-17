# EDITOR_V2_GEO_STORY_BEFORE_AFTER.md

**Date:** 2026-08-16  
**Mode:** REAL VIDEO VALIDATION / HARDENING (no train, no commit, no push)  
**Principle:** GEO = ROUTE UNDERSTANDING + STORY STRUCTURE + CONTINUITY PROTECTION — **not** fame→KEEP

## Design changes shipped

| Module | Role |
|--------|------|
| `route_timeline.py` | `ROUTE_TIMELINE` — UNKNOWN allowed, no guessing |
| `route_events.py` | Structured `ROUTE_EVENTS` |
| `story_arc.py` | `EDIT_STORY_ARC` (ORIGIN→…→DESTINATION) |
| `geo_story_value.py` | `GEO_STORY_VALUE` 0–1 = narrative role, not landmark fame |
| `route_continuity.py` | `KEEP_FOR_CONTINUITY` near route events; severe technical still REMOVE |
| `edit_map.py` | Route timeline + story arc tracks + event table |
| `edit_score.py` | Location score weakened; fame reasons removed |
| DB migration | `editor_v2_2_geo_story` additive columns |

**Forbidden behavior avoided:** Manhattan/Bridge ≠ automatic KEEP.

---

## Test asset A — day (`ade75dd072e3d137`)

Source: `/Volumes/SV_CACHE/DJI_素材库/.../DJI_20260725160312_0002_D.MP4` (unchanged)

### 1) ROUTE_TIMELINE
- Entries: 1 collapsed span `UNKNOWN` for full duration  
- **unknown_pct = 100%** (no geo DB detections for this asset; no path landmark tokens)  
- Honest: did **not** invent Brooklyn/Manhattan labels

### 2) Route events
- `START @ 0s` (UNKNOWN)  
- `DESTINATION_APPROACH @ 1740.9s`  
- `END @ 1892.3s`

### 3) GEO_STORY_VALUE
- TRAVEL baseline ≈ **0.30** (unknown travel context)  
- ORIGIN / DESTINATION_APPROACH / END raise narrative value → continuity keep near bookends  
- **Not** boosted by “famous place” (none known)

### 4) Continuity protections
- `continuity_keep_count = 30` (START/DESTINATION/END windows)  
- Reasons include `KEEP_FOR_CONTINUITY` + `route_events:START` etc.  
- Bookends remain PROTECTED

### 5) BEFORE vs AFTER edit plan

| | BEFORE | AFTER |
|--|-------:|------:|
| KEEP | 175 | 173 |
| REMOVE | 126 | 118 |
| SHORTEN | 76 | 86 |
| PROTECTED | 2 | 2 |
| Decision flips | — | **40 / 379** |

Notable AFTER effect: early segments near START promoted SHORTEN→KEEP for continuity (`KEEP_FOR_CONTINUITY`), not because location is famous.

### 6) Preview
- BEFORE: `artifacts/editor_v2/ade75dd072e3d137/before_geo_story/EDITOR_V2_PREVIEW.mp4` (~721s)  
- AFTER: regenerating → `.../after_geo_story/EDITOR_V2_PREVIEW.mp4` + canonical `EDITOR_V2_PREVIEW.mp4`

### 7) UNKNOWN geo %
**100%**

---

## Test asset B — geo-present (`32c7c2631658bcce`)

### 1) ROUTE_TIMELINE
- Single label **`I-4`** for full drive (from OCR/route_segments)  
- unknown_pct = **0%**  
- **Caveat:** single OCR route label is weak evidence (not OSM map-match). Still evidence-based, not invented borough/bridge names.

### 2) Events
- `START`, `HIGHWAY_ENTER`, `DESTINATION_APPROACH`, `END` (all on I-4)

### 3–4) Story / continuity
- Arc: ORIGIN → TRAVEL → DESTINATION (`I-4` → `I-4`)  
- `continuity_keep_count = 29`

### OSM
**NOT AVAILABLE** (PBF not installed) — map-match still pending.

---

## EDIT_MAP

Upgraded files:
- `artifacts/editor_v2/ade75dd072e3d137/EDIT_MAP.html`
- `artifacts/editor_v2/32c7c2631658bcce/EDIT_MAP.html`

Shows: edit track · ROUTE TIMELINE · STORY ARC · events table · click panel with EDIT_SCORE + GEO_STORY_VALUE + KEEP_FOR_CONTINUITY reason.

---

## Errors

| Item | Status |
|------|--------|
| Source mutation | none |
| Training | none |
| Commit/Push | none |
| Day rich places | unavailable (no geo detections) — correctly UNKNOWN |
| OCR route quality | weak (`I-4`) — flagged; needs OSM/GPS |

## Next (still no train)

1. Geo backfill / OSM PBF for real bridge/tunnel/borough events  
2. Re-run AFTER preview open for human review when render finishes  
3. Collect human `review_form` only  
