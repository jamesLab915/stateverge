# EDITOR_V2_AUDIT.md

**Repo:** StateVerge  
**Date:** 2026-08-15  
**Branch base:** `feature/geo-understand` → `feature/editor-v2`

## Executive summary

Existing closed pipeline is reusable: **discover → analyze → geo_understand → MAKE/SKIP → edit_plan → render → QC → YouTube → learn**.

Editor V2 adds Scene DNA + continuity-aware EDL **on top**, without replacing Studio modes or autonomous DB.

| Need | Status |
|------|--------|
| Scene DNA package | NOT AVAILABLE → build `stateverge.editor` |
| Segment-accurate Studio trim | NOT AVAILABLE (contract reserved) → FFmpeg EDL preview adapter |
| Geo continuity | REUSE `geo/route_inference.py` |
| PySceneDetect | REUSE `video-agent/agents/scene_detect.py` (optional) |
| Visual embeddings | NOT AVAILABLE |
| OCR | REUSE geo tesseract (optional) |

## Discovery / analyze / edit_plan / render

See full matrix in implementation notes. Primary modules:

- `src/stateverge/autonomous/workers.py` — discover/analyze/render/QC
- `src/stateverge/autonomous/media_probe.py` — asset_id + ffprobe
- `src/stateverge/autonomous/understanding.py` — path heuristics
- `src/stateverge/geo/*` — geo timeline + continuity
- `scripts/nyc_auto/davinci_studio_adapter.py` — edit_plan
- `scripts/davinci_studio/*` — Folder Studio v1
- `src/stateverge/autonomous/qc.py` — technical QC
- `src/stateverge/autonomous/learning_cycle.py` — REAL_YOUTUBE_DATA learn

## Asset ID

Canonical: `media_probe.asset_id_for` = `sha1(path.resolve())[:16]`.  
Editor V2 must use the same ID.

## Storage

- Raw: `/Volumes/SV_CACHE|SV_BACKUP/DJI_素材库` (immutable)
- Artifacts: `artifacts/editor_v2/<asset_id>/`, `data/editor_v2/`
- Never write under source trees

## Safety

Additive schema only. No source mutation. No DB wipe.
