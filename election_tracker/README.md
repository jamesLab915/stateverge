# STATEVERGE ELECTION TRACKER — Phase 1

**STATEVERGE | AMERICA VOTES** · *Every State. Every Race. Every Shift.*

This is a data-first tracker for the 2026 U.S. midterms. It has a SQLite database with full change
history, the 2026 race calendar seeded from official sources, state-level presidential results for
2000–2024, validators that fail on impossible numbers, and five graphics templates. The templates
draw only from the database.

Spec: [`docs/spec_v1.md`](docs/spec_v1.md) · Sources and licensing:
[`docs/data_sources.md`](docs/data_sources.md) · Missing or unverified data:
[`docs/data_gaps.md`](docs/data_gaps.md)

## Phase 1 focus: X posts

The Phase 1 deliverable is a **ready-to-post X package** per topic, which you post by hand. There
is no X API and no auto-posting.

```bash
.venv/bin/python -m election_tracker post national
```

```bash
.venv/bin/python -m election_tracker post state GA
```

```bash
.venv/bin/python -m election_tracker post history PA
```

```bash
.venv/bin/python -m election_tracker post samples
```

`post samples` builds the national, GA, MI and PA examples. Each package is written to
`output/x_posts/<date>_<template>_<slug>/` and contains:

- `image.png` — 1600×900, 16:9
- `post_en.txt` and `post_zh.txt` — draft text filled from DB values only. Each must fit X's
  280-character limit (CJK characters count 2) or the command fails. Each ends with the data-type
  label, the source and "Updated <date>".
- `sources.json` — every source (URL, retrieved_at, license), the data types, the character
  counts and a publishable flag.

Validators block the post the same way they block renders, and unverified values are never
stated. For example, governor parties are omitted from the text and marked "pending" on the image.
The 9:16 exports and election-night live mode still work but are deprioritized for Phase 1.

## Quick start

Run these from the repo root. The repo's `.venv` already has matplotlib and Pillow, and nothing
else is required.

```bash
.venv/bin/python -m election_tracker build
```

`build` creates the DB, seeds it from `data/raw/2026-10-15/`, imports the 2000–2024 presidential
results and runs every validator. It works offline.

```bash
.venv/bin/python -m election_tracker render national --out election_tracker/output
```

```bash
.venv/bin/python -m election_tracker render-samples
```

```bash
.venv/bin/python -m unittest discover -s election_tracker/tests -t .
```

## Commands

| Command | What it does |
|---|---|
| `init-db` | create the schema and the change-history triggers |
| `fetch-sources [--date]` | download a fresh raw snapshot (network, opt-in) |
| `seed [--snapshot DIR]` | states, current officeholders, 2026 races; unknowns go to `data_gaps` |
| `import-historical [--csv F --source-id S]` | MIT presidential 2000–2024 importer with integrity checks |
| `validate` | Senate = 100 (holdovers included), House = 435 (218 for control), Governors = 36, label rules |
| `render <template> --out DIR` | `national`, `state --state GA`, `history --state US`, `candidates --state PA --year 2024` or `--race-id ID`, `election-night [--office senate]` or `--year 2024` (replay) |
| `--aspect 16x9 / 9x16 / both` | X (1920×1080) and Shorts/Stories (1080×1920); writes PNG + SVG |
| `--allow-unverified` | renders a stamped DRAFT instead of failing when unverified rows are used |
| `post national\|state ST\|history ST\|samples` | X-ready package: 1600×900 PNG, post_en/zh.txt (≤280), sources.json |
| `gaps [--write]` | report of missing and unverified data (writes `docs/data_gaps.md`) |
| `history`, `rollback ID`, `mark-verified TABLE ROWID --by NAME` | audit trail, undo, human review |

The DB path defaults to `election_tracker/data/election_tracker.db`. Override it with `--db` or
the `ELECTION_TRACKER_DB` environment variable.

## Layout

```
election_tracker/
  schema.sql          tables + historical_state_summary view
  db.py               connect/init, history triggers, upsert, rollback, mark_verified
  validate.py         arithmetic + label + DB validators (hard-fail)
  seed/               reference constants, snapshot manifest/fetch, 2026 seeder
  importers/          presidential_mit.py
  charts/             base frame/theme, tile map, 01–05 templates
  x_post.py           X post packages (image + EN/ZH text + sources.json)
  cli.py              python -m election_tracker …
  data/raw/<date>/    raw source snapshots + manifest.json (sha256, retrieved_at, license)
  output/samples/     sample renders (draft/ holds the --allow-unverified example)
  tests/              unittest suite (51 tests)
```

## Guarantees enforced in code

- **Nothing is invented.** The candidates, polls, results, events and ratings tables are empty
  until verified rows are entered. Templates refuse to draw a comparison when there is no data.
- **Every row has provenance.** Each row carries `source_id`, `last_updated`, `last_verified` and
  `verification_status`. Each source carries its URL, retrieval time, sha256 and license note.
- **Every image is labeled.** It shows a data-type badge (OFFICIAL / UNOFFICIAL / POLLING /
  FORECAST / HISTORICAL), its sources and an "updated" timestamp. `check_labels` blocks a forecast
  or rating from appearing under a results label.
- **Every write is versioned.** Inserts, updates and deletes are logged as JSON in
  `change_history`, and `rollback` reverses any one of them.
- **Unverified values never appear as fact.** For example, governor party (which the NGA list
  doesn't publish) shows as "pending verification" unless the render is an explicit DRAFT.

## Not in Phase 1

Live scraping, polls/ratings adapters, AI-written captions (posts use fixed templates), X API
publishing, video and the website.
See `docs/spec_v1.md` for the phase plan.
