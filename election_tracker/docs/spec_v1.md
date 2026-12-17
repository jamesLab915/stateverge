# STATEVERGE ELECTION TRACKER — Spec v1.0 (summary)

**Brand:** STATEVERGE | AMERICA VOTES
**Slogan:** Every State. Every Race. Every Shift.
**Spec date:** 2026-10-15 (cycle: 2026 U.S. midterms, general election Tuesday 2026-11-03)

## Goal

A data-first U.S. election tracking and content system: track every 2026 federal + gubernatorial
race in all 50 states, keep a historical results database, and generate red/blue scoreboard
graphics (and later bilingual captions, X posts, Shorts video and a website) **only from verified
database rows**.

## Core principles

1. **DATA FIRST.** Every number on every graphic comes from a database row. Graphics are drawn
   programmatically (Python → SVG/PNG). No AI-drawn numbers, no hand-typed numbers in templates.
2. **VERIFY BEFORE PUBLISHING.** Rows carry `verification_status`. Unverified rows can only be
   rendered as a stamped **DRAFT — NOT FOR PUBLICATION** image; human review flips them to verified.
3. **NEVER FABRICATE.** No invented polls, results, candidates, ratings or vote counts. Unknown
   fields stay `NULL` and are listed in the data-gaps report.
4. **DISTINGUISH DATA TYPES.** Every graphic is labeled with one or more of
   `OFFICIAL` · `UNOFFICIAL` · `POLLING` · `FORECAST` · `HISTORICAL`. Forecasts/ratings are never
   labeled or drawn as results.
5. **SOURCE + TIME ON EVERY IMAGE.** Every image footer shows its sources and an "updated" timestamp.
6. **IMPOSSIBLE MATH HARD-FAILS.** Validators run before every render:
   - Senate: D + R + I + undecided/up = **100**, counting holdover seats not up this cycle;
     independents' caucus shown.
   - House: seats sum to **435**; control threshold **218**.
   - Governors: sum to the number of governor races (**36** in 2026), never mixed with Congress.
   - Forecasts/ratings never labeled as results.
7. **Not every state has every race.** The 2026 calendar is derived from official sources
   (Senate class, specials, state governor terms), not assumed.
8. **Secrets in env vars only.** No API keys in code or config.
9. **Respect source terms.** No scraping where terms forbid it; license noted per source.

## Data model (Phase 1)

| Entity | Key fields |
|---|---|
| states | 50 + DC, FIPS, region, 2020 apportionment House seats |
| races | race_id, cycle year, election date, state, district, office (senate/house/governor/president), senate class, election type (regular/special/runoff/primary), incumbent + party, race status, rating + rating source |
| candidates | race, name, party (D/R/I/other), caucus, incumbent flag, status |
| polls / poll_results | dates, pollster, sample size, population, methodology, MoE, source |
| results | race, candidate, votes, pct, reporting %, `result_status` official/unofficial/certified |
| historical_results | year, office, state, candidate, party, votes, total |
| officeholders | current Senate/House/Governor seat holders (incl. vacancies) |
| events | event type, race, time, source, verification status, importance score |
| sources | URL, publisher, retrieved_at, sha256, license note |
| change_history | every insert/update/delete as JSON, for rollback |

Every data row carries `source_id`, `last_updated`, `last_verified`, `verification_status`.

## Graphics templates (Phase 1)

| # | Template | Data |
|---|---|---|
| 01 | NATIONAL SCOREBOARD | Senate / House / Governors panels + state tile map |
| 02 | STATE BATTLE | a state's 2026 races, incumbents, ratings, presidential trend |
| 03 | HISTORICAL SHIFT | presidential margin 2000–2024 for a state or the nation |
| 04 | CANDIDATE COMPARISON | candidates of one race: votes / polls |
| 05 | ELECTION NIGHT | race-by-race results, reporting %, calls |

Style: dark navy tech look. D = blue, R = red, undecided/unrated = gray, independents = purple
(distinct from both parties). Exports: 16:9 (1920×1080, X) and 9:16 (1080×1920, Shorts/Stories).

## Stack

Python 3 + SQLite (Postgres later), matplotlib renderer (SVG + PNG), FastAPI + Next.js later,
NAS backup of DB and raw snapshots.

## Phases

- **Phase 1 (this build):** DB + schema + history/rollback, seed 2026 calendar from official
  sources, historical presidential import 2000–2024, validators, 5 chart templates, CLI, tests.
- **Phase 2:** source adapters for polls/ratings (licensed or permitted sources only), human
  review queue UI, event feed with importance scoring.
- **Phase 3:** AI bilingual (EN/中文) captions grounded on DB rows, human review, multi-account X
  publishing.
- **Phase 4:** Shorts video (FFmpeg), election-night live results ingestion, public website.

## Out of scope for Phase 1

Live scraping, AI captions, X API publishing, video, website.
