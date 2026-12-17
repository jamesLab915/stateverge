# EDITOR_V2_GIT_AUDIT.md

**Date:** 2026-08-15  
**Branch:** `feature/editor-v2`  
**Action taken:** audit only + safe `.gitignore` hardening  
**Forbidden actions not used:** `git reset --hard`, `git clean -fd`, delete media/DB, commit, push

## Why Cursor showed ~10070 Uncommitted Changes

| Metric | Count | Meaning |
|--------|------:|---------|
| `git status --porcelain` (normal) | **381** | Top-level dirty entries Cursor often collapses |
| `git ls-files --others --exclude-standard` (recursive) | **~76,642** | Every untracked file under untracked dirs |
| Cursor “~10070” + huge +/- | **UI aggregate** | Likely expanded untracked trees / line accounting over `data/` noise — **not** Editor V2 source size |

### Dominant recursive untracked noise (`data/`)

| Path prefix | ~files | Category |
|-------------|-------:|----------|
| `data/suno_browser_profile*` | ~66k | BROWSER_PROFILE / CACHE |
| `data/envato_browser_profile` | ~4.4k | BROWSER_PROFILE |
| `data/shorts_runtime` | ~1.5k | GENERATED_ARTIFACT / RUNTIME |
| `data/rumble_browser_profile` | ~1.3k | BROWSER_PROFILE |
| `data/*_upload_staging` | hundreds | TEMP / STAGING |
| `data/edit_agent` | ~431 | GENERATED_ARTIFACT |
| `artifacts/editor_v2` | dozens | EDITOR_ANALYSIS_OUTPUT |
| `data/editor_v2` | few | DATABASE_RUNTIME / REPORTS |

**Conclusion:** The huge change set is almost entirely **generated/cache/runtime/browser-profile** residue already sitting in the working tree, not a 10k-file Editor V2 rewrite.

## Classification (porcelain-level)

### Should eventually be reviewable (Editor V2)

| Class | Items |
|-------|-------|
| SOURCE_CODE | `src/stateverge/editor/**` (~25 py), `learning/**`, `training/**`, `geo/safety.py`, `start_stateverge_autonomous.sh` |
| CONFIG | `config/editor_v2.yaml` |
| MIGRATION | `data/editor_v2/migrations/001_editor_v2_1.sql` |
| DOCUMENTATION | `EDITOR_V2_*.md`, `docs/editor_v2/**` |
| TEST | (none dedicated yet beyond CLI `editor-test`) |

**True Editor V2 source delta ≈ 30–40 files** (reasonable).

### Should NOT be committed

| Class | Examples |
|-------|----------|
| CACHE | `data/ai_cache`, browser profiles |
| GENERATED_ARTIFACT | `data/edit_agent`, staging dirs |
| VIDEO / FRAME / PROXY | `*.mp4` already ignored; editor frames under cache |
| DATABASE_RUNTIME | `data/editor_v2/db/*.sqlite`, geo/autonomous DBs |
| LOG / TEMP | `.suno_*`, logs |
| EDITOR_ANALYSIS_OUTPUT | `artifacts/editor_v2/**`, `data/editor_v2/reports/**` |
| VENV / NODE_MODULES / BUILD | already ignored |

### Other dirty (pre-existing, unrelated to Editor V2)

~70 modified tracked files under `scripts/`, `config/`, `docs/tracking/`, etc. — **do not mix into an Editor V2 commit**.

## Safe fix applied

Updated `.gitignore` to ignore:

- `artifacts/editor_v2/`
- `data/editor_v2/{db,cache,reports}/` (keep `migrations/`)
- browser profiles / upload staging / runtime caches under `data/`

**No disk data deleted.** Sources / DBs / videos untouched.

## Post-ignore expectation

Recursive untracked count should drop by tens of thousands once ignore rules apply. Editor V2 intentional sources remain visible as `??` / `M`.

## Commit policy (this phase)

- **No commit**
- **No push**
- When committing later: stage **only** Editor V2 source/config/docs/migrations — never `data/` runtime or `artifacts/`.
