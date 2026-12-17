# EDITOR_V2_IMPLEMENTATION.md

**Date:** 2026-08-15  
**Branch:** `feature/editor-v2`  
**Model:** `editor_v2_heuristic_1`

## What shipped

Additive Editor V2 on top of the existing Autonomous + Geo stack. No source media mutation. No autonomous/geo DB wipe. Existing `./start_stateverge_autonomous.sh` commands preserved.

### Core pipeline

```
analyze (Scene DNA)
  → edit_score + continuity_engine
  → boring + highlight + rhythm compress
  → journey floor + bookend PROTECTED
  → opening_optimizer
  → driving_grammar (chronological + cold open)
  → EDL (edit_plan.json / .txt)
  → optional FFmpeg preview adapter
  → QC V2 (EDIT_QC_SCORE)
  → EDITOR_V2_REPORT.json
```

### New modules

| Path | Role |
|------|------|
| `config/editor_v2.yaml` | Tunable weights / thresholds / paths |
| `src/stateverge/editor/*` | Scene DNA → EDL → preview → QC |
| `src/stateverge/learning/editor_feedback.py` | Human override collection |
| `src/stateverge/learning/retention_mapper.py` | YT retention → segment interface |
| `src/stateverge/training/*` | Offline dataset / train / eval stubs |

### CLI (compatible)

```bash
./start_stateverge_autonomous.sh editor status
./start_stateverge_autonomous.sh editor analyze <video>
./start_stateverge_autonomous.sh editor plan <video>
./start_stateverge_autonomous.sh editor preview <video>
./start_stateverge_autonomous.sh editor qc <video>
./start_stateverge_autonomous.sh editor-test --limit 5
./start_stateverge_autonomous.sh editor benchmark
```

### Database (additive only)

New DB: `data/editor_v2/db/editor_v2.sqlite`  
Tables: `scene_dna`, `editor_decisions`, `editor_feedback`, `editor_versions`, `scene_performance`, `editor_runs`, `schema_migrations`  
Migration id: `editor_v2_1`  
Does **not** alter `stateverge_autonomous.db` or `geo_index.sqlite`.

### Reused modules

- `media_probe.asset_id_for` / `probe`
- `understanding.understand_asset`
- `geo` sidecars (`data/geo/sidecars/*.geo.json`) when present
- `geo.safety` (extended allowlist for `data/editor_v2/`, `artifacts/editor_v2/`)
- `autonomous.qc.qc_media` inside QC V2
- FFmpeg SAFE preview patterns (not Studio rewrite)
- Optional `video-agent/agents/scene_detect.py` (off by default)

### Explicitly NOT AVAILABLE (v1)

| Capability | Status |
|------------|--------|
| Optical-flow shake / true motion | heuristic priors |
| Visual embeddings | NOT AVAILABLE |
| Aggressive cinematic grade | intentionally disabled |
| Online model training / auto-promotion | stubs only |
| YouTube Analytics retention curves | interface ready; often UNAVAILABLE |
| DaVinci segment-accurate trim | Studio v1 reserved; FFmpeg adapter used |
| OSM map-match continuity | depends on geo backfill + PBF |

### Safety

- Source fingerprint checked before/after
- Derived writes only under repo `data/editor_v2/` + `artifacts/editor_v2/`
- Failure → explicit `error_code` (no silent fail)
- Destructive unknowns → SKIP + LOG pattern in safety helpers

### Design rules enforced

- Main route stays chronological
- Cold open 5–12s from same video only
- Cuts preferred; short crossfade only when needed
- No digital zoom / TikTok transitions
- Long audio default: music / strip original (config)
