# Architecture — StateVerge Autonomous YouTube OS

Orchestrator: `python -m stateverge.autonomous`  
Package: `src/stateverge/autonomous/`  
State DB: `data/autonomous/stateverge_autonomous.db` (SQLite, authoritative)  
Strategy: `data/strategy/current_strategy.json` (+ history JSONL)

```
RAW → discover → ingest/analyze → score/decide → edit_plan
    → render (SAFE: command+source ref; FULL: DaVinci Studio)
    → QC → metadata → upload(private) → analytics → learn → strategy
```

Renderers: DaVinci Folder Studio v1 via `davinci_studio_adapter` (modes frozen).  
FFmpeg: probe/QC/proxy; long ffmpeg path remains available via `nyc_long_daily`.  

Source media is never modified.
