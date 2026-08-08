# EDIT PLAN CONTRACT v1.0

Stable intermediate contract between **NYC Driving Autonomous Agent** (thinking)
and any **renderer** (execution).

```
Strategy Brain / Edit Learning
        ↓
   edit_plan.json   ← this contract
        ↓
 Renderer Adapter (DaVinci / FFmpeg / …)
        ↓
   finished MP4
```

**DaVinci Folder Studio does not think.** It only executes what an adapter
translates from this plan.

---

## File location (convention)

| Role | Path |
|------|------|
| Active plan | `data/edit_agent/plans/<asset_id>/edit_plan.json` |
| Proposal copy | `data/edit_agent/proposals/<YYYYMMDD>/<asset_id>_edit_plan.json` |
| Schema id | `schema_version: "1.0"` |

---

## Minimal required fields (v1 must have)

```json
{
  "schema_version": "1.0",
  "asset_id": "string",
  "production_type": "long | shorts",
  "renderer": "davinci_folder_studio",
  "mode": "driving_music | ferry_real | shorts_cinematic",
  "source": { "path": "/absolute/or/resolved/path.mp4" },
  "output_name": "basename_without_or_with.mp4"
}
```

Everything else is optional for adapter v1 but reserved for Strategy Brain.

---

## Full schema (target)

```json
{
  "schema_version": "1.0",
  "asset_id": "sha1-or-stable-id",
  "strategy_version": "driving_value_v1",
  "content_class": "night_manhattan",
  "production_type": "long",
  "renderer": "davinci_folder_studio",
  "mode": "driving_music",
  "source": {
    "path": "/Volumes/.../clip.MP4",
    "folder": null
  },
  "segments": [
    {
      "start": 0.0,
      "end": 1200.0,
      "reason": "full_source_v1",
      "score": 0.91
    }
  ],
  "target_duration_sec": 4200,
  "audio": {
    "source_volume": 0.05,
    "music_volume": 0.15,
    "music_profile": "night_drive"
  },
  "video": {
    "fps": 30,
    "intro": false,
    "opening_strategy": "strong_scene_first"
  },
  "metadata_context": {
    "route_summary": "",
    "locations": [],
    "weather": "",
    "time_of_day": "night"
  },
  "decision": {
    "why_make_this_video": "",
    "why_these_segments": "",
    "confidence": 0.84
  },
  "output_name": "nyc_night_manhattan_20260805",
  "studio": {
    "folder_mode": "driving_music",
    "notes": "Adapter maps strategy mode → Studio mode; volumes ignored by Studio v1"
  }
}
```

---

## Mode mapping (strategy → Studio v1)

Studio v1 production modes are **frozen**. Strategy labels map onto them:

| Strategy / content_class hint | Studio `--mode` |
|------------------------------|-----------------|
| `night_drive`, `manhattan_drive`, `highway_drive`, `driving_*`, default long | `driving_music` |
| `ferry`, `ferry_*` | `ferry_real` |
| `short_cinematic`, `shorts_*`, production_type=`shorts` | `shorts_cinematic` |

Adapters **must not** invent new Studio modes.

---

## Segments (v1 behavior)

- Studio v1 scans a **folder** and concatenates all clips; it does **not** yet
  honor per-segment `start`/`end` trim lists.
- Contract still stores `segments` for learning + future parameterized execution.
- Adapter v1: stage a folder containing only selected source file(s); full file
  duration is used. Segment trims are recorded in the plan as intent only.

---

## Audio / video parameters (reserved)

`audio.*` and `video.*` are **reserved**. Adapter v1 does **not** push custom
volumes into Studio — Studio mode presets (`ferry_real` / `driving_music` /
`shorts_cinematic`) own those behaviors.

Future: parameterized edit plan → Studio flags (only when Studio gains them).

---

## Compatibility with existing artifacts

| Existing artifact | Relation to edit_plan |
|-------------------|------------------------|
| `data/edit_agent/decisions.jsonl` | Post-hoc ledger (pick/cut/upload); can seed plan |
| `data/edit_agent/proposals/YYYYMMDD.json` | Ranked candidates; not yet edit_plan |
| `clean_proposal.json` (long daily) | Bad-shot cuts; optional future `segments` source |
| `driving_value` queues | Source ranking → `source.path` + scores |
| DaVinci `timeline_plan.json` | Studio-internal; **not** the agent contract |

---

## Validation rules

1. `schema_version` must be `"1.0"`.
2. `source.path` must exist as a file, **or** `source.folder` as a directory.
3. `renderer` for this integration is `"davinci_folder_studio"`.
4. `mode` after adapter mapping must be one of Studio’s three modes.
5. Unknown fields are ignored (forward-compatible).
