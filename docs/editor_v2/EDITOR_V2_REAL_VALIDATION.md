# EDITOR_V2_REAL_VALIDATION.md

**Date:** 2026-08-15  
**Branch:** `feature/editor-v2`  
**Mode:** REAL VIDEO VALIDATION / HARDENING  
**Commit/Push:** none (per directive)

## Acceptance checklist

| Item | Result |
|------|--------|
| git change audit | PASS → `EDITOR_V2_GIT_AUDIT.md` |
| 5 real videos analyzed | PASS (ffprobe + Scene DNA + frames sampled) |
| real Scene DNA | PASS under `artifacts/editor_v2/<id>/scene_dna.json` |
| real Edit Plans | PASS `edit_plan.json` + `.txt` |
| temporal smoothing | PASS `cut_rhythm_guard.py` (MIN_KEEP_RUN / MIN_REMOVE_RUN / hysteresis / neighbor) |
| continuity protection | PASS bookends PROTECTED; bridge/tunnel geo fields mostly null → limited route-protect |
| EDIT_MAP.html | PASS (all 5) |
| one real FFmpeg preview | PASS 12.0 min / 721.4s probed |
| opening contact sheet | PASS |
| QC | PASS |
| source files unchanged | PASS (size+mtime fingerprint) |
| autonomous health | PASS ONLINE |
| geo health | PASS |

---

## 1) Why ~10070 Cursor changes?

- `git status --porcelain` ≈ **333–381** entries
- Recursive untracked before ignore fix ≈ **76,642** (mostly `data/suno_browser_profile*`, envato/rumble profiles, staging)
- Cursor’s ~10k figure was an **UI aggregate of generated/cache noise**, not Editor V2 source size
- After safe `.gitignore` hardening: recursive untracked ≈ **895** (no disk deletes)

## 2) True Editor V2 source changes

Approximately **35–45 intentional files**:

- `src/stateverge/editor/**` (incl. new: `cut_rhythm_guard`, `edit_map`, `opening_contact_sheet`, `professional_qc`, `review_package`, hardened `render_adapter`)
- `config/editor_v2.yaml`
- `src/stateverge/learning/**`, `training/**`
- `start_stateverge_autonomous.sh`, `geo/safety.py`, `.gitignore`
- docs: `EDITOR_V2_*.md`

Runtime artifacts (`artifacts/editor_v2/**`, sqlite, reports) are **gitignored** — not source.

---

## 3–10) Five real test videos

| # | Bucket | Absolute path | Original | Predicted | KEEP% | REMOVE% | SHORTEN% | PROTECTED% | Opening |
|---|--------|---------------|----------|-----------|------:|--------:|---------:|-----------:|---------|
| 1 | bridge_geo | `/Volumes/SV_BACKUP/DJI_素材库/.../DJI_20260803204347_0030_D.MP4` | 1898.2s | 1235.7s | 46.4 | 33.2 | 20.0 | 0.4 | 1440–1445s score 58.1 |
| 2 | night | `/Volumes/SV_CACHE/DJI_素材库/.../DJI_20260730224737_0057_D.MP4` | 379.5s | 247.0s | 43.5 | 31.6 | 22.4 | 2.5 | 175–180s score 59.4 |
| 3 | day | `/Volumes/SV_CACHE/DJI_素材库/.../DJI_20260725160312_0002_D.MP4` | 1892.3s | 1229.8s | 46.2 | 33.3 | 20.1 | 0.4 | 1620–1625s score 64.3 |
| 4 | city | `/Volumes/SV_CACHE/DJI_素材库/.../DJI_20260718181954_0022_D.MP4` | 376.2s | 243.7s | 43.9 | 31.9 | 22.6 | 1.6 | 75–80s score 60.4 |
| 5 | other | `/Volumes/SV_CACHE/DJI_素材库/.../DJI_20260805163958_0083_D.MP4` | 1231.3s | 801.3s | 46.3 | 33.3 | 19.9 | 0.5 | 840–845s score 63.4 |

### Probe facts (examples)

- Day: 3840×2160, 29.97 fps, hevc, ~17.2 GB  
- Night: 3840×2160, 29.97 fps, hevc, ~3.4 GB  
- City: 3840×2160, 59.94 fps, hevc, ~4.3 GB  

### Classification honesty

- Filename **highway / tunnel** buckets were empty in scanned DJI set.
- `bridge_geo` was chosen from geo sidecar presence; timeline `bridge`/`tunnel` fields were **null** (geo confidence present, landmark rows empty).  
  → `bridge_tunnel` Scene DNA detections = 0 for this sample. Marked **LIMITED GEO DETAIL**.

---

## 11) Over-editing?

**Not flagged** after Cut Rhythm Guard.

- Median KEEP run ≈ **20s** (merged), short-run ratio ≈ 0–2%
- Cuts/min ≈ **3.8–4.0** (from 5s DNA windows with REMOVE blocks — not Shorts-style 2s spam)
- Earlier bug (hysteresis converting all REMOVE→SHORTEN) **fixed**

Still note: many REMOVE reasons are `rhythm_remove_filler` (pace compression on uniform street runs), not optical-flow “bad shot” proof. Vision-based boring detection remains heuristic.

## 12) Continuity problems?

- Bookends always **PROTECTED**
- No PROTECTED segment removed
- No bridge/tunnel entrance deletes detected (also: no bridge/tunnel scene_type from geo timeline)
- Continuity score field present; major route-transition protect needs richer geo timeline/landmarks

---

## 13–16) Preview / maps / scores (selected day video `ade75dd072e3d137`)

| Artifact | Path |
|----------|------|
| Preview | `artifacts/editor_v2/ade75dd072e3d137/EDITOR_V2_PREVIEW.mp4` |
| Same in review pack | `artifacts/editor_v2/review/ade75dd072e3d137/EDITOR_V2_PREVIEW.mp4` |
| EDIT_MAP | `artifacts/editor_v2/ade75dd072e3d137/EDIT_MAP.html` |
| Opening contact sheet | `artifacts/editor_v2/ade75dd072e3d137/opening_contact_sheet.jpg` |
| Review package | `artifacts/editor_v2/review/ade75dd072e3d137/` |

### Preview probe (real)

- duration **721.4s** (~12.0 min)
- 1920×1080 h264 @ 29.97 fps
- audio present
- size ≈ 399 MB
- structure: cold open 1620–1625s + chronological KEEP runs (20s) with REMOVE gaps

### Scores

| Metric | Value |
|--------|------:|
| PROFESSIONAL_EDIT_SCORE | **100** |
| CUT_QUALITY_SCORE | 100 |
| CONTINUITY_SCORE | 100 |
| EDIT_QC_SCORE (plan) | 85–95 PASS |

Frame-level black/frozen/duplicate: **NOT_AVAILABLE** (explicit).

---

## 17–19) QC / health

- Edit QC: **PASS** on all 5 plans  
- Professional QC on day preview: **PASS** (`media_qc.ok=true`)  
- Autonomous health: **ONLINE**  
- Geo health: **ok=true** (11 assets indexed; OSM PBF not installed)

## 20) Errors

| Error | Context | Resolution |
|-------|---------|------------|
| `FFMPEG_PREVIEW_EXCEPTION` | first 12‑min filter_complex attempt (timeout) | Replaced with segment+concat demuxer; **PASS** |
| Geo bridge false-positive select | JSON `"bridge": null` matched substring | Selector fixed to require truthy fields |
| Highway/tunnel file types | not found in sample | Used available day/night/city/other + geo asset |

No source mutations. No commits. No pushes. No storage migration.

---

## Hardening shipped this phase

1. `.gitignore` for editor artifacts + browser/runtime caches  
2. `cut_rhythm_guard.py` — MIN_KEEP_RUN / MIN_REMOVE_RUN / CUT_HYSTERESIS / NEIGHBOR_SMOOTHING  
3. `EDIT_MAP.html` generator  
4. Opening contact sheet  
5. Professional QC scores  
6. Human `review/` package + `review_form.json`  
7. Robust long preview renderer (12 min proven)  
8. CLI validation video selection prefers real mounted DJI + geo (truthy fields)

## Next (still no training)

1. Human review of `review/ade75dd072e3d137` via EDIT_MAP + preview  
2. Geo backfill with real bridge/tunnel landmarks for continuity protect proof  
3. Collect `editor_feedback` only — **do not train** until dataset exists  
4. Optional: raise median KEEP run toward 30–45s for even more cinematic pacing  
