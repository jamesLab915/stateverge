import shutil
import tempfile
from pathlib import Path

from election_tracker import db
from election_tracker.config import DEFAULT_SNAPSHOT

_BUILT: Path | None = None


def built_db_copy() -> Path:
    """Seed + import once per test run from the bundled snapshot, then hand out copies."""
    global _BUILT
    if _BUILT is None:
        from election_tracker.importers.presidential_mit import register_and_import
        from election_tracker.seed.seed_2026 import seed
        d = Path(tempfile.mkdtemp(prefix="et_base_"))
        _BUILT = d / "base.db"
        conn = db.connect(_BUILT)
        db.init_db(conn)
        seed(conn, DEFAULT_SNAPSHOT)
        register_and_import(conn, DEFAULT_SNAPSHOT)
        conn.close()
    d = Path(tempfile.mkdtemp(prefix="et_"))
    shutil.copy(_BUILT, d / "t.db")
    return d / "t.db"


def memory_db():
    conn = db.connect(":memory:")
    db.init_db(conn)
    db.insert(conn, "sources", {"source_id": "t", "name": "test", "publisher": "test", "url": "x",
                                "source_type": "editorial", "license_note": "test"})
    return conn


AUDIT = {"source_id": "t", "last_updated": "2026-10-15T00:00:00Z", "verification_status": "verified"}
