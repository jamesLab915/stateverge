"""CLI: python -m election_tracker <command> ...

  init-db                 create the SQLite schema (+ change-history triggers)
  fetch-sources [--date]  download a fresh raw snapshot of the official sources (opt-in network)
  seed [--snapshot DIR]   seed states, officeholders and the 2026 race calendar from a snapshot
  import-historical       import 2000–2024 presidential results (MIT Election Lab CSV)
  build                   init-db + seed + import-historical (offline, from the bundled snapshot)
  validate                run every math / labeling check; non-zero exit on failure
  render <template> --out DIR [--state XX] [--year N] [--race-id ID] [--office O]
                          [--aspect 16x9|9x16|both] [--allow-unverified]
       templates: national | state | history | candidates | election-night
  render-samples          render every template into output/samples/
  post national | post state GA | post history PA | post samples
                          X-ready package in output/x_posts/<date>_<slug>/ (image.png 1600x900,
                          post_en.txt, post_zh.txt, sources.json); blocked if any check fails
  gaps [--write]          report data still missing / unverified
  history [--table T] [--rowid N] | rollback CHANGE_ID | mark-verified TABLE ROWID --by NAME
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import db
from .config import DEFAULT_DB_PATH, DEFAULT_SNAPSHOT, PACKAGE_DIR, SAMPLES_DIR
from .validate import ValidationError, run_all


def _conn(args):
    return db.connect(args.db)


def cmd_init(args):
    conn = _conn(args)
    db.init_db(conn)
    print(f"schema ready: {args.db}")


def cmd_fetch(args):
    from .seed.snapshot import fetch_snapshot
    print(f"snapshot written: {fetch_snapshot(args.date)}")


def cmd_seed(args):
    from .seed.seed_2026 import seed
    conn = _conn(args)
    db.init_db(conn)
    for k, v in seed(conn, Path(args.snapshot)).items():
        print(f"  {k:22s} {v}")


def cmd_import(args):
    from .importers.presidential_mit import import_presidential, register_and_import
    conn = _conn(args)
    db.init_db(conn)
    if args.csv:
        if not args.source_id:
            sys.exit("--source-id is required with --csv (register the source first)")
        n = import_presidential(conn, Path(args.csv), args.source_id)
    else:
        n = register_and_import(conn, Path(args.snapshot))
    print(f"imported {n} candidate rows (president 2000–2024)")


def cmd_build(args):
    cmd_seed(args)
    cmd_import(argparse.Namespace(**{**vars(args), "csv": None}))
    cmd_validate(args)


def cmd_validate(args):
    conn = _conn(args)
    try:
        r = run_all(conn)
    except ValidationError as e:
        print("VALIDATION FAILED:")
        for p in e.problems:
            print("  ✗", p)
        sys.exit(1)
    s, h, g = r["senate"], r["house"], r["governors"]
    print("VALIDATION PASSED")
    print(f"  Senate   holdovers D {s['hold_d']} + R {s['hold_r']} + I {s['hold_i']} (caucus {s['i_caucus']}) "
          f"+ up {s['up']} = 100")
    print(f"  House    {h['composition']} = 435 (control 218)")
    print(f"  Governor {g['by_incumbent_party']} = {len(g['races'])} races")
    print(f"  History  president units per year {r['historical']}")


def render_one(conn, template, out_dir: Path, aspects, allow_unverified=False, state=None, year=None,
               race_id=None, office="senate", cycle=2026):
    from .charts import candidates, election_night, historical, national, state_battle
    if template == "national":
        spec, mod = national.build(conn, cycle, allow_unverified), national
    elif template == "state":
        spec, mod = state_battle.build(conn, state or "GA", cycle, allow_unverified), state_battle
    elif template == "history":
        spec, mod = historical.build(conn, state or "US", allow_unverified), historical
    elif template == "candidates":
        spec = (candidates.build_race(conn, race_id, allow_unverified) if race_id
                else candidates.build_historical(conn, year or 2024, state or "PA", allow_unverified))
        mod = candidates
    elif template == "election-night":
        spec = (election_night.build_replay(conn, year, allow_unverified=allow_unverified) if year
                else election_night.build_live(conn, cycle, office, allow_unverified))
        mod = election_night
    else:
        raise SystemExit(f"unknown template {template}")
    spec.validate(allow_unverified)
    paths = []
    for a in aspects:
        paths += mod.render(spec, a, out_dir)
    return spec, paths


def cmd_render(args):
    conn = _conn(args)
    run_all(conn)                     # global math checks before any image
    aspects = ["16x9", "9x16"] if args.aspect == "both" else [args.aspect]
    try:
        spec, paths = render_one(conn, args.template, Path(args.out), aspects, args.allow_unverified, args.state,
                                 args.year, args.race_id, args.office)
    except ValidationError as e:
        print("RENDER BLOCKED:")
        for p in e.problems:
            print("  ✗", p)
        sys.exit(1)
    if spec.gate.draft:
        print("DRAFT (not publishable):", "; ".join(spec.gate.summary()))
    for p in paths:
        print(p)


SAMPLES = [
    ("national", {}),
    ("national", {"allow_unverified": True}),
    ("state", {"state": "GA"}),
    ("state", {"state": "MI"}),
    ("history", {"state": "US"}),
    ("history", {"state": "PA"}),
    ("candidates", {"state": "PA", "year": 2024}),
    ("election-night", {"office": "senate"}),
    ("election-night", {"year": 2024}),
]


def cmd_samples(args):
    conn = _conn(args)
    run_all(conn)
    out = Path(args.out)
    for tpl, kw in SAMPLES:
        sub = out / "draft" if kw.get("allow_unverified") else out
        spec, paths = render_one(conn, tpl, sub, ["16x9", "9x16"], **kw)
        flag = " [DRAFT]" if spec.gate.draft else ""
        print(f"{tpl:15s} {kw}{flag}")
        for p in paths:
            if p.suffix == ".png":
                print("   ", p.relative_to(PACKAGE_DIR) if p.is_relative_to(PACKAGE_DIR) else p)


X_SAMPLES = [("national", None), ("state", "GA"), ("state", "MI"), ("history", "PA")]


def cmd_post(args):
    from .x_post import build_package, x_weight
    conn = _conn(args)
    jobs = X_SAMPLES if args.kind == "samples" else [(args.kind, args.target)]
    for kind, target in jobs:
        try:
            out = build_package(conn, kind, target, Path(args.out) if args.out else None)
        except ValidationError as e:
            print(f"POST BLOCKED ({kind} {target or ''}):")
            for p in e.problems:
                print("  ✗", p)
            sys.exit(1)
        en = (out / "post_en.txt").read_text().strip()
        zh = (out / "post_zh.txt").read_text().strip()
        print(f"{out}  [en {x_weight(en)}/280 · zh {x_weight(zh)}/280]")


def cmd_gaps(args):
    conn = _conn(args)
    rows = conn.execute("SELECT table_name, field, reason, COUNT(*) n, GROUP_CONCAT(row_key, ', ') keys "
                        "FROM data_gaps WHERE resolved_at IS NULL GROUP BY table_name, field, reason "
                        "ORDER BY n DESC").fetchall()
    unverified = conn.execute(
        "SELECT 'officeholders' t, office || ':' || state_po k, verification_status s, notes FROM officeholders "
        "WHERE verification_status != 'verified' UNION ALL SELECT 'races', race_id, verification_status, notes "
        "FROM races WHERE verification_status != 'verified'").fetchall()
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("candidates", "polls", "results", "events")}
    lines = ["# Data gaps report", "", "Generated by `python -m election_tracker gaps --write` from the local database.", "",
             "## Empty tables (nothing entered — nothing invented)", ""]
    lines += [f"- `{t}`: {n} rows" for t, n in counts.items()]
    lines += ["", "## Open field gaps", "", "| table | field | rows | reason | examples |", "|---|---|---|---|---|"]
    for r in rows:
        ex = ", ".join(r["keys"].split(", ")[:4]) + (" …" if r["n"] > 4 else "")
        lines.append(f"| {r['table_name']} | {r['field']} | {r['n']} | {r['reason']} | {ex} |")
    lines += ["", "## Rows not yet verified (need human review)", ""]
    by = {}
    for u in unverified:
        by.setdefault((u["t"], u["s"], u["notes"]), []).append(u["k"])
    for (t, s, note), keys in by.items():
        lines.append(f"- **{t}** ({s}, {len(keys)}): {', '.join(keys[:8])}{' …' if len(keys) > 8 else ''} — {note}")
    text = "\n".join(lines) + "\n"
    if args.write:
        p = PACKAGE_DIR / "docs" / "data_gaps.md"
        p.write_text(text)
        print(f"written {p}")
    else:
        print(text)


def cmd_history(args):
    for r in db.history(_conn(args), args.table, args.rowid, args.limit):
        print(f"#{r['change_id']} {r['changed_at']} {r['op']:6s} {r['table_name']}[{r['row_rowid']}] "
              f"{(r['new_row'] or r['old_row'])[:120]}")


def cmd_rollback(args):
    db.rollback_change(_conn(args), args.change_id)
    print(f"rolled back change #{args.change_id}")


def cmd_mark(args):
    db.mark_verified(_conn(args), args.table, args.rowid, args.by)
    print(f"{args.table}[{args.rowid}] marked verified by {args.by}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m election_tracker", description="STATEVERGE | AMERICA VOTES tracker")
    ap.add_argument("--db", default=str(DEFAULT_DB_PATH))
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("init-db").set_defaults(fn=cmd_init)
    p = sp.add_parser("fetch-sources"); p.add_argument("--date"); p.set_defaults(fn=cmd_fetch)
    for name, fn in (("seed", cmd_seed), ("build", cmd_build)):
        p = sp.add_parser(name); p.add_argument("--snapshot", default=str(DEFAULT_SNAPSHOT)); p.set_defaults(fn=fn)
    p = sp.add_parser("import-historical")
    p.add_argument("--snapshot", default=str(DEFAULT_SNAPSHOT))
    p.add_argument("--csv"); p.add_argument("--source-id"); p.set_defaults(fn=cmd_import)
    sp.add_parser("validate").set_defaults(fn=cmd_validate)
    p = sp.add_parser("render")
    p.add_argument("template", choices=["national", "state", "history", "candidates", "election-night"])
    p.add_argument("--out", default=str(PACKAGE_DIR / "output"))
    p.add_argument("--state"); p.add_argument("--year", type=int); p.add_argument("--race-id")
    p.add_argument("--office", default="senate", choices=["senate", "house", "governor"])
    p.add_argument("--aspect", default="both", choices=["16x9", "9x16", "both"])
    p.add_argument("--allow-unverified", action="store_true", help="render a stamped DRAFT instead of failing")
    p.set_defaults(fn=cmd_render)
    p = sp.add_parser("render-samples"); p.add_argument("--out", default=str(SAMPLES_DIR)); p.set_defaults(fn=cmd_samples)
    p = sp.add_parser("post", help="write an X post package: image.png + post_en/zh.txt + sources.json")
    p.add_argument("kind", choices=["national", "state", "history", "samples"])
    p.add_argument("target", nargs="?", help="state code for state/history (history defaults to US)")
    p.add_argument("--out", help="output root (default output/x_posts)"); p.set_defaults(fn=cmd_post)
    p = sp.add_parser("gaps"); p.add_argument("--write", action="store_true"); p.set_defaults(fn=cmd_gaps)
    p = sp.add_parser("history"); p.add_argument("--table"); p.add_argument("--rowid", type=int)
    p.add_argument("--limit", type=int, default=30); p.set_defaults(fn=cmd_history)
    p = sp.add_parser("rollback"); p.add_argument("change_id", type=int); p.set_defaults(fn=cmd_rollback)
    p = sp.add_parser("mark-verified"); p.add_argument("table"); p.add_argument("rowid", type=int)
    p.add_argument("--by", required=True); p.set_defaults(fn=cmd_mark)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
