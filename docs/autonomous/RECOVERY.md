# Recovery

| Failure | Behavior |
|---------|----------|
| Volume unmounted | discover skips missing dirs; retry next cycle |
| Render fail | asset → ERROR / NEEDS_ATTENTION; sources untouched |
| Upload fail | NEEDS_ATTENTION; no duplicate video_id write |
| OAuth expired | upload worker fails; human reauth required |
| DB lock | SQLite timeout 60s; WAL mode |
| Crash mid-cycle | idempotent transitions; re-run `once` |

Rollback strategy: `data/strategy/backups/` + strategy_history.jsonl.
