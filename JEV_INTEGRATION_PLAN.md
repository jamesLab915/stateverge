# JEV Decision Layer — Integration Plan (Phase 2 deliverable)

Status: **plan only, no production code written yet.** Waiting for confirmation before Phase 4.

## 0. A blocker that has to be resolved before Phase 4

I don't have any verified information about what "JEV" actually is — no API docs, no
endpoint, no auth scheme, no response schema. The only description I've seen is an
unattributed claim (Stanford group, 100B data points/15min) that reads like unverified
social-media copy, not documentation. I'm not going to write `jev_client.py` against
an API I can't see.

**Two ways to proceed, your call:**

- **(a)** You have real JEV docs/credentials → send them (endpoint, auth, request/response
  shape) and I'll wire `jev_client.py` to the real thing.
- **(b)** You don't, and "JEV" is really just naming the *architectural role* ("a cheap
  structured pre-classifier") → I build `jev_client.py` as a clean pluggable interface
  and ship a **placeholder backend** that answers the exact same structured questions
  using a cheap `gpt-4o-mini` call (same model already used everywhere else in this
  pipeline, ~$0.0001/event). It gets you the real architecture — shadow mode, confidence
  gate, decision logging, fallback safety, evaluation harness — today, with a swappable
  adapter for whenever a real JEV shows up.

Everything below is written so either answer drops in without changing the rest of the
design.

## 1. Current pipeline (Phase 1 scan result)

```
src/stateverge/cn_news/
  __init__.py
  states.py          — event state machine (DETECTED/WATCHING/CANDIDATE/READY_FOR_LLM/...)
  db.py              — SQLite schema + helpers, DEFAULT_DB_PATH = data/cn_news/db/cn_news.sqlite
  ingest_rss.py      — RSS pull (feedparser)
  ingest_x.py        — X API pull (OAuth1, graceful 402/403 degrade)
  cluster.py         — rule-based keyword/time-window clustering (no embeddings yet)
  heat.py            — 0-100 rule-based heat score, no LLM
  storylines.py      — rule-based long-thread tagging
  summarize.py       — LLM call #1 (gpt-4o-mini): 10-field WHAT_HAPPENED/... draft
  race_snapshot.py   — LLM call #2: state race snapshot, freshness-tiered
  translate_official.py — LLM call #3: Tier-1 official doc translation
  draft.py           — automated SOP lint + drafts table writes
  format_post.py     — assembles X-post text (compact, weight-aware)
  publish.py         — actual X API posting (only ever called with a human-named draft_id)
  archive/           — (new today, not yet wired to the pipeline) political_claims groundwork

scripts/cn_news/
  run_ingest_cycle.py         — the LaunchAgent entrypoint: ingest → cluster → heat → storyline tag
  generate_drafts.py          — runs summarize.py over READY_FOR_LLM events
  generate_race_snapshot.py, translate_official_batch.py — the other two LLM entrypoints
  review_queue.py             — read-only, prints formatted posts for NEEDS_REVIEW
  publish_draft.py            — takes one draft_id on the CLI, posts it, nothing else

config/stateverge_cn_sources_v1.json  — 3-tier source list + heat/budget constants
.env                                   — OPENAI_API_KEY, OPENAI_MODEL (already in use)
.secrets/x_twitter/statevergecn_api.json — X OAuth creds (gitignored)
```

DB tables today: `sources, raw_items, events, drafts, posts, source_health, llm_spend,
storylines, race_snapshots, official_translations`.

LaunchAgent: `com.stateverge.cn_news_ingest`, every 300s, runs `run_ingest_cycle.py`.

Every LLM call site already follows the same shape: build evidence from `raw_items`,
call OpenAI with `response_format=json_object`, record cost into `llm_spend`. The
Decision Layer should follow this exact shape, not invent a new one.

## 2. Where the Decision Layer inserts

Your target flow: `SOURCE → Python Rule Layer → JEV → Confidence Gate → Deep LLM → ...`

Mapped onto what exists: **Python Rule Layer = ingest_rss/ingest_x + cluster.py +
heat.py (all already zero-LLM, already rule-based).** JEV sits right after
`cluster.assign_events()` and evaluates each *touched* event — in parallel with, not
instead of, `heat.compute()`.

```
run_ingest_cycle.py:
  ingest_rss / ingest_x
  cluster.assign_events(con)
  storylines.tag_new_events(con)
  for event in touched_events:
      heat.compute(con, event_id)              # existing — still the ONLY thing that
      db.update_event_heat(...)                # controls real routing in shadow mode
      + decision.router.evaluate(con, event_id) # NEW — observes only, writes event_decisions
```

`decision.router.evaluate()` never touches `events.status`, never calls
`summarize.py`/`race_snapshot.py`/`translate_official.py`, never calls `publish.py`.
In shadow mode it is a pure side-observer: read event → ask JEV/placeholder the
structured questions → write one row to `event_decisions` → return.

## 3. New files

```
src/stateverge/cn_news/decision/
  __init__.py
  schemas.py     — dataclasses: EventState (input), JevAnswer (output), decision enum
  questions.py   — the 7 yes/no questions + event_type choice + importance score,
                   each a separate small prompt/field — not one giant prompt
  jev_client.py  — pluggable: real HTTP client if JEV creds exist, else the
                   gpt-4o-mini placeholder backend; try/except wraps every call
  thresholds.py  — IMPORTANCE_HIGH/MEDIUM, CONFIDENCE_HIGH/MEDIUM/LOW, all
                   constants live here only, nothing hardcoded elsewhere
  router.py      — confidence-gate logic (LLM_ESCALATE / WAIT_MORE_SOURCES /
                   LLM_REVIEW / ARCHIVE), reads thresholds.py, writes event_decisions
  shadow.py       — the shadow-mode guard: asserts router output can never mutate
                   events/drafts/posts while JEV_SHADOW_MODE=true
  evaluation.py  — Phase 10 queries: escalate/archive/wait counts, importance>=8
                   vs actually-published rate, precision/recall once labels exist
```

Nothing under `ingest/`, `filters/`, `cluster/`, `verification/`, `llm/`, `draft/`,
`publish/`, `tracking/` gets created or touched — your spec's target tree assumes a
subdirectory reorg of the existing flat modules, and I'm not doing that reorg (it's
exactly the "rewrite the existing project" your own principle #1 rules out). `decision/`
is the only new directory; everything else stays exactly where it is.

## 4. Database migration

New table, additive only, via the same `try: ALTER ... except sqlite3.OperationalError`
migration pattern already used for `events.storyline_id`:

```sql
CREATE TABLE IF NOT EXISTS event_decisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id TEXT NOT NULL,
  jev_relevance REAL,
  jev_importance REAL,
  jev_breaking_probability REAL,
  jev_duplicate_probability REAL,
  jev_needs_verification INTEGER,   -- 0/1
  jev_llm_probability REAL,
  jev_confidence REAL,
  decision TEXT NOT NULL,           -- LLM_ESCALATE | WAIT_MORE_SOURCES | LLM_REVIEW | ARCHIVE | FALLBACK_EXISTING_PIPELINE
  decision_reason TEXT,
  llm_escalated INTEGER NOT NULL DEFAULT 0,
  model TEXT,
  latency_ms INTEGER,
  estimated_cost_usd REAL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_event_decisions_event ON event_decisions(event_id);
```

Append-only by design (your requirement — full history per event, not last-value-wins).
No existing table's columns change.

## 5. Fallback behavior (Phase 12/16 requirement)

```python
try:
    answer = jev_client.ask(event_state)          # real API or placeholder, whichever is configured
except (TimeoutError, requests.RequestException, json.JSONDecodeError) as exc:
    log_error(exc)
    decision = "FALLBACK_EXISTING_PIPELINE"
    # existing heat.py routing is untouched either way — this path just means
    # event_decisions gets an honest "we couldn't ask" row instead of a real answer
```

`JEV_ENABLED=false` or missing `JEV_API_KEY` → `router.evaluate()` short-circuits to
the same `FALLBACK_EXISTING_PIPELINE` row without attempting a call. Either way
`run_ingest_cycle.py` keeps running exactly as it does today — nothing in the existing
5-minute cycle can be blocked or slowed to failure by this layer.

## 6. Config additions (`.env`, none exist yet)

```
JEV_API_KEY=
JEV_ENABLED=true
JEV_SHADOW_MODE=true
JEV_TIMEOUT=8
JEV_MAX_DAILY_REQUESTS=2000
```

No key gets hardcoded anywhere — same `load_dotenv(REPO / ".env")` pattern already used
in `summarize.py`/`race_snapshot.py`/`translate_official.py`.

## 7. What this plan deliberately does NOT touch

Video pipeline, `src/stateverge/autonomous/` (the video/YouTube system), `publish.py`'s
one-draft-at-a-time design, `archive/` (today's political-claims groundwork — unrelated,
not touched by this), any existing threshold in `heat.py` or `config/stateverge_cn_sources_v1.json`.
Shadow mode means real routing behavior is provably unchanged — `heat.py` remains the
only thing deciding what actually happens, for the entire shadow-mode period.

## 8. Next step

Waiting on: **(a) real JEV docs, or (b) go-ahead to build the gpt-4o-mini placeholder
backend under the same interface.** Once you pick, Phase 4 (schemas/questions/client/
thresholds/router/shadow) + Phase 5 (migration) + Phase 6 (wire into `run_ingest_cycle.py`
as a shadow-only side call) + Phase 7 (tests: missing key, timeout, malformed response,
API error — all asserting the existing pipeline's output is byte-identical with JEV on
vs off) all follow the same shape already used for `summarize.py` et al., so there's no
open design question blocking them — just the (a)/(b) choice above.
