"""SQLite access, schema init, change-history triggers and rollback."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import DEFAULT_DB_PATH, PACKAGE_DIR

SCHEMA_VERSION = "1"

# Tables whose every write is recorded in change_history (and therefore can be rolled back).
TRACKED_TABLES = (
    "sources", "states", "officeholders", "races", "candidates", "polls", "poll_results",
    "results", "historical_results", "events",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path or DEFAULT_DB_PATH)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]


def _json_obj(cols: list[str], alias: str) -> str:
    return "json_object(" + ", ".join(f"'{c}', {alias}.{c}" for c in cols) + ")"


def _install_history_triggers(conn: sqlite3.Connection) -> None:
    for table in TRACKED_TABLES:
        cols = _columns(conn, table)
        new_j, old_j = _json_obj(cols, "NEW"), _json_obj(cols, "OLD")
        conn.executescript(f"""
            CREATE TRIGGER IF NOT EXISTS trg_{table}_ins AFTER INSERT ON {table} BEGIN
                INSERT INTO change_history(table_name,row_rowid,op,old_row,new_row)
                VALUES ('{table}', NEW.rowid, 'INSERT', NULL, {new_j});
            END;
            CREATE TRIGGER IF NOT EXISTS trg_{table}_upd AFTER UPDATE ON {table} BEGIN
                INSERT INTO change_history(table_name,row_rowid,op,old_row,new_row)
                VALUES ('{table}', NEW.rowid, 'UPDATE', {old_j}, {new_j});
            END;
            CREATE TRIGGER IF NOT EXISTS trg_{table}_del AFTER DELETE ON {table} BEGIN
                INSERT INTO change_history(table_name,row_rowid,op,old_row,new_row)
                VALUES ('{table}', OLD.rowid, 'DELETE', {old_j}, NULL);
            END;
        """)


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript((PACKAGE_DIR / "schema.sql").read_text())
    _install_history_triggers(conn)
    conn.execute("INSERT OR REPLACE INTO schema_meta(key,value) VALUES ('schema_version', ?)", (SCHEMA_VERSION,))
    conn.commit()


def insert(conn: sqlite3.Connection, table: str, row: dict) -> int:
    cols = list(row)
    cur = conn.execute(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
        [row[c] for c in cols],
    )
    return cur.lastrowid


def upsert(conn: sqlite3.Connection, table: str, row: dict, key: list[str]) -> int:
    """Insert, or update the existing row matched on `key` only if something changed.

    Unchanged rows are left alone so re-seeding does not spam change_history.
    """
    where = " AND ".join(f"{k} IS ?" for k in key)
    existing = conn.execute(f"SELECT rowid AS _rid, * FROM {table} WHERE {where}", [row[k] for k in key]).fetchone()
    if existing is None:
        return insert(conn, table, row)
    ignore = {"last_updated"}
    changed = {c: v for c, v in row.items() if c not in ignore and existing[c] != v}
    if changed:
        changed["last_updated"] = row.get("last_updated", utc_now())
        sets = ", ".join(f"{c} = ?" for c in changed)
        conn.execute(f"UPDATE {table} SET {sets} WHERE rowid = ?", [*changed.values(), existing["_rid"]])
    return existing["_rid"]


def flag_gap(conn: sqlite3.Connection, table: str, row_key: str, field: str, reason: str) -> None:
    conn.execute(
        "INSERT INTO data_gaps(table_name,row_key,field,reason,created_at) VALUES (?,?,?,?,?) "
        "ON CONFLICT(table_name,row_key,field) DO UPDATE SET reason=excluded.reason, resolved_at=NULL",
        (table, row_key, field, reason, utc_now()),
    )


def mark_verified(conn: sqlite3.Connection, table: str, rowid: int, reviewer: str) -> None:
    """Human review step: flip a row to verified (recorded in change_history)."""
    if table not in TRACKED_TABLES:
        raise ValueError(f"unknown table {table}")
    note = f"verified by {reviewer} at {utc_now()}"
    n = conn.execute(
        f"UPDATE {table} SET verification_status='verified', last_verified=?, last_updated=?, "
        f"notes = CASE WHEN notes IS NULL THEN ? ELSE notes || ' | ' || ? END WHERE rowid=?",
        (utc_now(), utc_now(), note, note, rowid),
    ).rowcount
    if n != 1:
        raise ValueError(f"{table} rowid {rowid} not found")
    conn.commit()


def history(conn: sqlite3.Connection, table: str | None = None, rowid: int | None = None, limit: int = 50):
    sql, args = "SELECT * FROM change_history WHERE 1=1", []
    if table:
        sql += " AND table_name = ?"; args.append(table)
    if rowid is not None:
        sql += " AND row_rowid = ?"; args.append(rowid)
    sql += " ORDER BY change_id DESC LIMIT ?"; args.append(limit)
    return conn.execute(sql, args).fetchall()


def rollback_change(conn: sqlite3.Connection, change_id: int) -> None:
    """Undo one change. The undo itself is recorded in change_history, so it is reversible too."""
    ch = conn.execute("SELECT * FROM change_history WHERE change_id = ?", (change_id,)).fetchone()
    if ch is None:
        raise ValueError(f"change {change_id} not found")
    table, rid = ch["table_name"], ch["row_rowid"]
    if table not in TRACKED_TABLES:
        raise ValueError(f"table {table} is not tracked")
    if ch["op"] == "INSERT":
        conn.execute(f"DELETE FROM {table} WHERE rowid = ?", (rid,))
    else:
        old = json.loads(ch["old_row"])
        cols = [c for c in old if c in _columns(conn, table)]
        if ch["op"] == "UPDATE":
            sets = ", ".join(f"{c} = ?" for c in cols)
            conn.execute(f"UPDATE {table} SET {sets} WHERE rowid = ?", [old[c] for c in cols] + [rid])
        else:  # DELETE → re-insert with the same rowid
            conn.execute(
                f"INSERT INTO {table} (rowid, {', '.join(cols)}) VALUES (?, {', '.join('?' for _ in cols)})",
                [rid] + [old[c] for c in cols],
            )
    conn.commit()
