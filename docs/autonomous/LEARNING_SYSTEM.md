# Learning System

Layers:

1. **Observation** — `data/strategy/learning_observations.jsonl`  
2. **Hypothesis** — `data/strategy/hypotheses.jsonl`  
3. **Strategy update** — version bump in `current_strategy.json` only when outcomes ≥ 8  

Feedback path:

YouTube Studio CSV → `edit_outcome_ingest` → `outcomes.jsonl` + labels →  
`edit_learning_agent retrain` → driving_value weights + clip_window →  
`StrategyMemory.bump_from_learning`

Cold start: `confidence≈0.35`, heuristic thresholds until data accumulates.

Reward: prefer long-term watch value proxies (retention/CTR from CSV) over raw views; never buy engagement.
