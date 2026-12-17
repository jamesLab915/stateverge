# Driving Intelligence V3 — Existing System Audit

Date: 2026-08-26  
Scope: StateVerge repo as-is. Do **not** rewrite Scene DNA / GEO / Route Timeline / Edit Block / YouTube Learning.

Verdict used below:

| Tag | Meaning |
|-----|---------|
| EXISTING | Production-usable; V3 must wrap, not duplicate |
| PARTIAL | Present but incomplete / heuristic / empty data |
| MISSING | Required by V3, not in repo |
| BROKEN | Present but commonly empty, skipped, or unsafe to rely on alone |
| REUSABLE | Import and call from `driving_intelligence` |

---

## 1. Scene DNA

**EXISTING / REUSABLE**

- `src/stateverge/editor/scene_dna.py` — `build_scene_dna()`
- Persist: `data/editor_v2/db/editor_v2.sqlite` table `scene_dna`
- Artifact: `artifacts/editor_v2/<asset_id>/scene_dna.json`
- Features: visual quality, motion priors, geo sidecar join, interest score, scene_type

**PARTIAL**

- Window default is 5s analysis units (editor_v2.yaml), not 30–120s long-form shots
- Motion is explainable **priors**, not optical flow (`motion_analyzer.py`: “optical flow NOT AVAILABLE in v1”)
- Shake is a neutral prior (20.0) when flow is missing
- Path/filename understanding is mixed into geo when sidecar is empty

**REUSE:** call `build_scene_dna` for the **selected** asset; V3 `DRIVING_SCENE` is a wider schema mapped from DNA + geo + quality samples.

---

## 2. GEO

**EXISTING / REUSABLE**

- Package: `src/stateverge/geo/`
- Pipeline: `pipeline.py` `process_asset()` — metadata → sample frames → OCR → map match → sidecar
- DB: `data/geo/db/geo_index.sqlite` (`assets`, `gps_points`, `visual_detections`, `route_segments`, `asset_tags`, `geo_evidence`, `scan_runs`)
- Sidecars: `data/geo/sidecars/<asset_id>.geo.json`
- CLI: `python -m stateverge.geo scan|status|search|map`
- Source safety: `geo/safety.py` — READ-ONLY source, derived writes only
- Metadata GPS: `geo/metadata.py` (exiftool ISO6709 / Composite GPS)
- OCR: `geo/vision.py` (tesseract if present)
- Sampler: `geo/sampler.py`

**PARTIAL / BROKEN (data)**

- Many sidecars exist with **empty timeline, landmarks=[], confidence=0, band=UNKNOWN**
- `map_matcher.py` is **borough-center distance**, not a full OSM graph match. Comment: “Full OSM graph matching requires downloaded PBF + processed graph (Phase 2+)”
- `has_continuous_gps` always False in metadata extractor; iPhone/DJI often single-point or **no GPS**
- OSMnx is **not installed** in `.venv`
- DJI library scanned: **0 sibling .srt** files; sample Osmo file had Duration but **no GPSLatitude**

**MISSING for V3**

- GPX sidecar ingest
- DJI SRT / timed-metadata track parser
- Mapillary tools adapter
- Real OSM road/neighborhood/POI enricher (OSMnx or Overpass)

**REUSE:** `process_asset`, `extract_metadata`, `match_asset`, `GeoDB`, sidecars. V3 geo layer **wraps** these and adds GPX/SRT/OSM/Mapillary adapters.

---

## 3. Route Timeline

**EXISTING / REUSABLE**

- `src/stateverge/editor/route_timeline.py` — `ROUTE_TIMELINE_v1`
- Fusion: `route_evidence.py`, `route_events.py`, `route_continuity.py`, `continuity_windows.py`
- Honest UNKNOWN preferred over fabricated places (`MIN_LABEL_CONF = 0.55`)

**PARTIAL**

- Schema is per-**single asset** analysis, not a library-wide `route_id` graph
- Reverse query “route → retrieve video” is not a first-class index
- When geo sidecar is empty, timeline is mostly UNKNOWN

**REUSE:** `build_route_timeline` / fused spans. V3 `ROUTE_TIMELINE` extends with `route_id`, `segment_id`, `from_location`, `to_location`, bidirectional retrieval.

---

## 4. Edit Block / Editor V2

**EXISTING / REUSABLE**

- Pipeline: `src/stateverge/editor/pipeline.py` — analyze → plan → preview → QC
- Blocks: `edit_block_builder.py` (analysis 5s ≠ final cut unit; coalesces KEEP runs)
- Continuity: `continuity_engine.py`, `route_continuity.py`
- Boring/highlight: `boring_detector.py`, `highlight_detector.py`
- Natural cuts: `natural_cut_finder.py`
- Micro-gap repair, cut rhythm guard, professional QC, EDL
- Story arc: `story_arc.py` (ORIGIN / TRAVEL / APPROACH / TRANSITION / HIGHLIGHT / DEPARTURE / DESTINATION)
- Geo story value: **context not fame→KEEP** (`geo_story_value.py`) — matches V3 GEO-as-context rule
- CLI: `python -m stateverge.editor`
- Config: `config/editor_v2.yaml`

**PARTIAL**

- `render_adapter.py` renders **preview ~45s**, not 20–60 min masters
- Long-form median shot 30–120s is only implicit via block coalescing
- Preview concat is not the daily long publisher

**REUSE:** plan_video / edit blocks / QC / story arc. V3 adds long renderer + PLAN→SELECT→ASSEMBLE→REVIEW→REVISE loop.

---

## 5. Preview / Critic / Revise

| Piece | Status |
|-------|--------|
| Preview render | EXISTING (`render_adapter.render_preview_from_edl`) — short only |
| Professional QC / edit_qc | EXISTING (`professional_qc.py`, `qc_v2.py`) |
| Autonomous QC media | EXISTING (`autonomous/qc.py`) — probe size/duration/streams |
| Black/frozen/audio-pop detectors | PARTIAL — marked `NOT_AVAILABLE` in QC JSON |
| Critic agent (LLM review) | MISSING as a named module; QC is heuristic |
| Revise loop | PARTIAL — `try_repair_once` in qc_v2; not multi-agent |

---

## 6. YouTube analytics / learning

**EXISTING / REUSABLE**

- `src/stateverge/autonomous/youtube_analytics.py` — `REAL_YOUTUBE_DATA` only; `UNAVAILABLE` when OAuth missing
- `learning/editor_feedback.py`, `learning/retention_mapper.py`
- `training/train_editor_ranker.py` from `scene_dna`
- `scripts/nyc_auto/video_training_agent_v1.py`, `edit_learning_agent_v1.py`
- `scripts/nyc_auto/driving_value_engine_v1.py` — catalog/score/export queues; `data/driving_value/recommended_long_queue.json` has **real** `views_7d` labels

**PARTIAL**

- Search demand / seasonality collectors: MISSING
- Trend scores must stay `REAL_SIGNAL | HEURISTIC | UNKNOWN` — engine already honest about YouTube

---

## 7. Render / FFmpeg

**EXISTING / REUSABLE**

- Long daily: `scripts/nyc_auto/nyc_long_daily_build_v1.py` (VideoToolbox h264, mux, music, original audio)
- Editor preview: ffmpeg concat demuxer, input-seek, never writes source
- `autonomous/media_probe.py` — ffprobe + `asset_id_for`
- Live radio ffmpeg runner (audio)

**PARTIAL**

- No V3 long-form **edit-plan** renderer (segment KEEP list → 20–60 min master)
- Daily pipeline is mostly **single-file re-encode**, not understand→plan→retrieve

---

## 8. Metadata / database / vector index / scanner

| Store | Status |
|-------|--------|
| Geo SQLite | EXISTING `data/geo/db/geo_index.sqlite` |
| Editor SQLite | EXISTING `data/editor_v2/db/editor_v2.sqlite` |
| Autonomous DB | EXISTING `data/autonomous/` |
| Driving value catalog JSON | EXISTING `data/driving_value/catalog_cache.json` |
| `driving_memory.sqlite` | **MISSING** (V3) |
| Vector / embedding index | **MISSING** (no FAISS/chroma for scenes) |
| Video scanner | EXISTING: geo `scan.py`, driving_value `list_videos`, autonomous workers |

---

## 9. POI / landmarks / captions

**PARTIAL / REUSABLE**

- `scripts/auto_caption/location_knowledge.py` — SQLite seed of NYC landmarks with **sourced-style** facts (Wikipedia-era dates). Uses OpenAI for copy. **Not wired** into editor/geo.
- `scripts/auto_caption/extract_gps.py` — iPhone GPS via exiftool/ffprobe
- Path regex landmarks in `autonomous/understanding.py`

**MISSING**

- OSM/Wikidata live resolver with evidence URLs
- Landmark matcher from GPS radius + OCR
- Ban on unsourced historical hallucination (seed file is better than LLM, still needs source_urls on every narration fact)

---

## 10. Music

**EXISTING / REUSABLE**

- `config/nyc_long_daily_v1.json` music pools under `/Volumes/SV_CACHE/04_AUDIO/music`
- ~28 mp3 tracks present (ambient / cinematic / rain piano)
- Editor `audio_plan.py`

**PARTIAL vs V3**

- Daily default is **original** cabin audio (channel rule). V3 spec wants **background music**, original **0–5%** unless valuable.
- V3 must be a **story/style decision**, not a forced overlay.

---

## 11. Long daily / driving value (production)

**EXISTING**

- `config/nyc_long_daily_v1.json` — DJI recursive sources, 15–120 min, driving_value ranker, autonomy full
- Sources currently mounted:
  - `/Volumes/SV_BACKUP/DJI_素材库` (~82 videos)
  - `/Volumes/Stateverge/MASTER_IMPORT/FROM_8TB_M2/DJI_素材库` (~274)
  - `/Volumes/Stateverge/MASTER_IMPORT/FROM_4TB_SSD_1/DJI_素材库` (~267)
  - `/Volumes/SV_CACHE/DJI_素材库` **not mounted**
- Sample duration ~24 min (1481s), files up to ~17 GB 4K

**PARTIAL**

- Picker is duration/SKU/value ranker — **not** visual+geo+POI+story route opportunity
- `single_source_only: true` — no multi-clip geographic story assemble

---

## 12. Control Center

**EXISTING** `src/studio_dashboard/` (FastAPI). **Not extended this round** (CLI + DB first; UI would delay MVP).

---

## 13. V3 required — MISSING (build now)

| Module | Action |
|--------|--------|
| `driving_intelligence/schemas.py` DRIVING_SCENE | NEW (map from DNA/geo) |
| `video_understanding/*` | NEW wrappers around sampler/quality/OCR/motion |
| `research/lfg_adapter` | NEW interface; **not** production model |
| GEO V3 (resolver, map match, route builder, OSM) | NEW wrap + OSM/Nominatim |
| Mapillary adapter | NEW |
| POI engine | NEW (+ seed from location_knowledge, with URLs) |
| Route opportunity + trend interfaces | NEW |
| Footage retrieval / embedding search | NEW (metadata filter + feature hash) |
| `driving_memory.sqlite` | NEW |
| Route story planner (INTRO…OUTRO) | NEW (reuse story_arc as input) |
| DRIVE_ONLY / GUIDED_DRIVE | NEW |
| Narration + TTS backends | NEW (DISABLED OK) |
| Map visual (static PNG) | NEW (editor only writes JSON place map) |
| Editor V3 PLAN/SELECT/ASSEMBLE/REVIEW | NEW wrap of V2 |
| Long render + EDIT_QC.json | NEW |
| Publishing title/desc/chapters | NEW (chapters from timeline only) |
| Production lineage | NEW |
| CLI `python -m driving_intelligence` | NEW |
| `compute_capabilities.py` | NEW |

---

## 14. Research adapters (do not vendor)

### LFG (`Applied-Intuition-Open-Source/LFG`)

- ~1.45B params; paper runtime **5 Hz on RTX 5090**
- PyTorch 2.4+; CUDA recommended; CPU fallback exists but not practical for batch 4K driving on M1
- **Verdict: `LFG_FUTURE_GPU_REQUIRED`**
- Production continues without LFG (stub `infer_*` → NOT_AVAILABLE)

### Mapillary tools

- Useful for video+GPX timestamp→coordinate
- Not in venv; adapter only; NO_GPS path required

### CutClaw (`GVCLab/CutClaw`)

- Multi-agent Playwriter / Editor / Reviewer; music-synchronized **short** montage from hours of footage
- **ADOPT:** PLAN → SELECT → REVIEW → REVISE; hierarchical decompose
- **ADAPT:** long natural shots, route continuity first (not beat-sync jump cuts)
- **IGNORE:** MLLM-heavy stack, music-as-temporal-spine for Shorts-style cutting

### travel-map-animator (`B0LLEX/travel-map-animator`)

- Inspiration only; V3 ships static OSM/matplotlib `route_map.png`

---

## 15. Build rules for this round

1. Do not rewrite Scene DNA, GEO pipeline, Route Timeline, Edit Block, YouTube analytics.
2. Do not move/rename/modify original videos.
3. Do not download giant models (LFG, π³, large VLMs).
4. Do not mock GPS, landmarks, or trend numbers.
5. Apple Silicon: sampled frames, ffprobe, incremental SQLite, stream-copy long mux when possible.
6. Control Center page deferred.

**Reusable import surface (V3 must use):**

```
stateverge.geo.pipeline.process_asset
stateverge.geo.metadata.extract_metadata
stateverge.geo.map_matcher.match_asset
stateverge.geo.db.GeoDB
stateverge.editor.scene_dna.build_scene_dna
stateverge.editor.pipeline.plan_video
stateverge.editor.route_timeline.build_route_timeline
stateverge.editor.edit_block_builder.build_edit_blocks
stateverge.editor.qc_v2.edit_qc
stateverge.editor.visual_quality.sample_segment_quality
stateverge.autonomous.media_probe.probe, asset_id_for
stateverge.autonomous.youtube_analytics
stateverge.autonomous.qc.qc_media
```
