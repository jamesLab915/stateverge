"""Copy a stopped SQLite queue to a fresh, stopped, private directory. Never overwrite."""
import hashlib
import os
from pathlib import Path
import sqlite3
import sys


def restore(source, destination):
    source, destination = Path(source).absolute(), Path(destination).absolute()
    if source.resolve()!=source or destination.resolve()!=destination:
        raise ValueError("no aliases")
    if source.stat().st_uid!=os.getuid() or source.stat().st_mode & 0o077:
        raise PermissionError("private source required")
    path = source/'operations.sqlite'
    if path.is_symlink() or path.stat().st_uid!=os.getuid():
        raise PermissionError("invalid source")
    src = sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    try:
        src.execute('BEGIN')
        if not src.execute("SELECT 1 FROM controls WHERE k='stop' AND v='1'").fetchone():
            raise RuntimeError("stop queue first")
        destination.mkdir(mode=0o700)
        target = destination/'operations.sqlite'
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
            def digest(db):
                return hashlib.sha256('\n'.join(db.iterdump()).encode()).hexdigest()
            if dst.execute('PRAGMA integrity_check').fetchall()!=[('ok',)] or digest(src)!=digest(dst):
                raise RuntimeError("restore failed")
            return digest(dst)
        finally:
            dst.close()
    finally:
        src.close()


if __name__=='__main__':
    os.umask(0o077)
    print(restore(*sys.argv[1:]))
