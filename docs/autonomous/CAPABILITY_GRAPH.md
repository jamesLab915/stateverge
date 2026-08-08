# Capability Graph

```mermaid
flowchart TB
  RAW[RAW_DJI_Inbox] --> Ingest[Ingest_ffprobe]
  Ingest --> Catalog[driving_value_catalog]
  Catalog --> Score[driving_value_score]
  Score --> Brain[StrategyBrain]
  Brain -->|SKIP| Arch[ARCHIVED]
  Brain -->|MAKE| Plan[edit_plan.json]
  Plan --> Adapter[DavinciStudioAdapter]
  Adapter --> Studio[DaVinci_Folder_Studio_v1]
  Plan --> FFmpegAlt[nyc_long_daily_ffmpeg]
  Studio --> QC[QC_Agent]
  FFmpegAlt --> QC
  QC -->|fail| QCF[QC_FAILED]
  QC -->|pass| Meta[Title_Thumb_Desc]
  Meta --> Upload[YouTube_private_unlisted]
  Upload --> YT[YouTube]
  YT --> Analytics[Analytics_CSV_or_API]
  Analytics --> Learn[edit_learning_agent]
  Learn --> StratMem[StrategyMemory]
  StratMem --> Brain
```

## Workers (orchestrator)

| Worker | Input status | Output status | Wraps |
|--------|--------------|---------------|-------|
| discover | — | DISCOVERED/INGESTED | path scan + ffprobe |
| analyze | INGESTED | ANALYZED | probe + name TOD/weather |
| score | ANALYZED | VALUE_SCORED | driving_value queues/features |
| decide | VALUE_SCORED | SELECTED/REJECTED | StrategyBrain |
| plan | SELECTED | EDIT_PLANNED | edit_plan builder + adapter |
| render | EDIT_PLANNED | RENDERED | Studio adapter or ffmpeg |
| qc | RENDERED | QC_PASSED/FAILED | ffprobe QC |
| metadata | QC_PASSED | METADATA_READY | title templates |
| upload | METADATA_READY | UPLOADED | youtube_upload private |
| analytics | PUBLISHED/UPLOADED | ANALYTICS_PENDING→… | CSV ingest |
| learn | ANALYTICS | LEARNING_COMPLETE | edit_learning retrain |
