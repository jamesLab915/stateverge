"""Refresh local, sanitized telemetry from explicit evidence. No production writes."""
import hashlib
import json
from pathlib import Path
from stateverge.media_identity import inventory_report

FILES = {"RESTORE.md","StateVerge.sha256","StateVerge.zip",
         "StateVerge_Control_Center.sha256","StateVerge_Control_Center.zip"}


def check_backup(folder):
    folder = Path(folder)
    try:
        lines = (folder/"SHA256SUMS").read_text().splitlines()
        if len(lines)!=len(FILES) or {s[66:] for s in lines}!=FILES:
            return False
        for line in lines:
            path = folder/line[66:]
            if path.is_symlink() or not path.is_file():
                return False
            with path.open("rb") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=line[:64]:
                    return False
        return True
    except OSError:
        return False


def refresh(q, inventory, backup):
    now = q.clock()
    metrics = inventory_report(inventory,12,2)
    snapshots = {"inventory":dict(metrics,observed_at=now),
                 "backup":{"verified":check_backup(backup),"observed_at":now,"snapshot":Path(backup).name},
                 "observed":{"at":now,"storage":{n:Path("/Volumes",n).is_dir()
                             for n in ("Stateverge","SV_CACHE","SV_BACKUP","SV_TRANSFER")}}}
    with q.change():
        q.db.executemany("INSERT OR REPLACE INTO controls VALUES(?,?)",
                         [(k,json.dumps(v)) for k,v in snapshots.items()])
        q.log(None,"refresh","local_evidence")
    return snapshots
