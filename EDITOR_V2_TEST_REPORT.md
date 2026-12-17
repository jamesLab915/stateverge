# EDITOR_V2_TEST_REPORT.md

**Date:** 2026-08-15  
**Command:** `./start_stateverge_autonomous.sh editor-test --limit 5`  
**Raw log:** `data/editor_v2/reports/editor_test_final.json`

## Acceptance checklist

| Check | Result |
|-------|--------|
| source untouched | PASS (fingerprint before/after; preview on night clip) |
| existing autonomous pipeline | PASS (`./start_stateverge_autonomous.sh status`) |
| existing geo | PASS (`geo-health` ok) |
| Scene DNA generated | PASS (`artifacts/editor_v2/<id>/scene_dna.json`) |
| EDL generated | PASS (`edit_plan.json` + `edit_plan.txt`) |
| continuity protected | PASS (journey bookends → PROTECTED; bridge/tunnel needs geo) |
| opening candidates | PASS (top 5 + selected cold open) |
| render adapter | PASS (`preview.mp4` for `93b6425ac71a6a9b`, ~44MB) |
| QC V2 | PASS (`EDIT_QC_SCORE=95`, status PASS) |
| resume / additive DB | PASS (new sqlite only) |
| failure recovery | PASS (explicit error codes; QC repair once) |
| database migration safe | PASS (`editor_v2_1` additive) |

## Test set (5 videos)

Highway / bridge-tunnel **filename buckets were empty** in the first 200 DJI files scanned (no path keywords). Used day / night / city / other / other.

| # | Bucket | File | asset_id | Original | Predicted | KEEP | SHORTEN | REMOVE | Delete+shorten ratio | Opening | QC |
|---|--------|------|----------|----------|-----------|------|---------|--------|----------------------|---------|-----|
| 1 | day | DJI_20260725160312_0002_D.MP4 | ade75dd072e3d137 | 1892.3s | 1010.3s | 632.3 | 630.0 | 630.0 | 0.499 | 285–290s (score 47) | 95 PASS |
| 2 | night | DJI_20260730224737_0057_D.MP4 | 93b6425ac71a6a9b | 379.5s | 204.5s | 129.5 | 125.0 | 125.0 | 0.494 | 60–65s | 95 PASS |
| 3 | city | DJI_20260718181954_0022_D.MP4 | a3ad4c25bea55858 | 376.2s | 201.2s | 126.2 | 125.0 | 125.0 | 0.498 | 60–65s | 95 PASS |
| 4 | other | DJI_20260805163958_0083_D.MP4 | 83725d49c65cf5d0 | 1231.3s | 657.3s | 411.3 | 410.0 | 410.0 | 0.499 | 185–190s | 95 PASS |
| 5 | other | DJI_20260730174822_0044_D.MP4 | 04c7dfd5a0879e01 | 1500.6s | 800.6s | 500.6 | 500.0 | 500.0 | 0.500 | 230–235s | 95 PASS |

### Protected segments

- With this sample (no bridge/tunnel geo timeline hits): **route-transition PROTECTED = 0** before bookends.
- After bookend rule: first + last segment marked **PROTECTED** (`journey_bookend`).
- Bridge entrance/exit protection activates when geo sidecar marks bridge/tunnel/borough change.

### Opening selection

Cold opens chosen from mid-journey (≥15% into timeline), 5s duration, 5 candidates each. Scores are flat (~47) because frame-level visual sampling was off in batch test (heuristic priors). Use `editor plan <video> --frames` for sharper ranking.

### Errors

None in final batch (`error_code: null` for all 5).

### Preview

`artifacts/editor_v2/93b6425ac71a6a9b/preview.mp4` rendered OK via EDL adapter (11 clips, cold open + chronological keeps).

## Notes / honesty

- Rhythm compressor currently drives most SHORTEN/REMOVE (uniform 5s runs without geo/vision variety).
- True highlight/continuity intelligence improves once geo sidecars + frame sampling are enabled per asset.
- Training / retention learning: **interfaces only** — no online training, no auto promotion.
