"""Content identity and source eligibility. No global database or implicit writes."""
from __future__ import annotations

import hashlib
import math
import sqlite3
import statistics
import struct
import subprocess
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path


def safe_path(path, root):
    real = Path(path).resolve(strict=True)
    if not real.is_relative_to(Path(root).resolve(strict=True)) or not real.is_file():
        raise ValueError("outside media root")
    return real


def stamp(path):
    st = path.stat()
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


@lru_cache(maxsize=512)
def digest(path, signature):
    with path.open("rb") as stream:
        result = hashlib.file_digest(stream, "sha256").hexdigest()
    if stamp(path) != signature:
        raise OSError("source changed")
    return result


def quality(width, height, seconds):
    if min(width, height) <= 0 or not math.isfinite(seconds) or seconds < 4:
        return "FILE_INVALID"
    return "PORTRAIT" if height > width * 1.05 else "AVAILABLE"


class History:
    """One scan. Missing same-name evidence is a hold, never a positive match."""

    def __init__(self, paths, resolve=lambda p: p, known_hashes=()):
        self.paths = set()
        self.inodes = set()
        self.sizes = defaultdict(list)
        self.missing = set()
        self.hashes = set(known_hashes)
        for raw in set(paths):
            path = Path(raw)
            self.paths.add(path)
            try:
                physical = Path(resolve(path)).resolve(strict=True)
                sig = stamp(physical)
                if not physical.is_file():
                    raise OSError
                self.paths.add(physical)
                self.inodes.add(sig[:2])
                self.sizes[sig[2]].append((physical, sig))
            except (OSError, RuntimeError, ValueError):
                self.missing.add(path.name.casefold())

    def classify(self, path, root, metadata, remember=True):
        try:
            real = safe_path(path, root)
            sig = stamp(real)
            if real in self.paths or sig[:2] in self.inodes:
                return "DUPLICATE_BLOCKED"
            check = quality(*metadata)
            if not sig[2] or check != "AVAILABLE":
                return check if sig[2] else "FILE_INVALID"
            matches = self.sizes.get(sig[2], ())
            if matches or self.hashes:
                sha = digest(real, sig)
                if sha in self.hashes:
                    return "DUPLICATE_BLOCKED"
                for candidate, prior in matches:
                    if stamp(candidate) != prior:
                        return "LEGACY_UNVERIFIED"
                    if digest(candidate, prior) == sha:
                        return "DUPLICATE_BLOCKED"
            if {real.name.casefold(), Path(path).name.casefold()} & self.missing:
                return "LEGACY_UNVERIFIED"
            if remember:
                self.inodes.add(sig[:2])
                self.sizes[sig[2]].append((real, sig))
            return "AVAILABLE"
        except (OSError, ValueError, RuntimeError):
            return "FILE_INVALID"


def fingerprints(gray_frames, pcm=None):
    """Three 9x8 luma thumbnails -> dHash. PCM -> relative 100 ms energy changes.
    Similarity hints only. Never classify a duplicate using these alone.
    """
    codes = []
    for frame in gray_frames:
        if len(frame) != 72:
            raise ValueError("expected 9x8 grayscale")
        bits = [frame[i] > frame[i+1] for i in range(72) if i % 9 != 8]
        codes.append(f"{sum(int(v) << i for i, v in enumerate(bits)):016x}")
    if not codes:
        raise ValueError("no frames")
    audio = None
    if pcm:
        energies = [sum(x*x for x, in struct.iter_unpack("<h", pcm[i:i+1600]))
                    for i in range(0, len(pcm)-1599, 1600)]
        if len(energies) > 1:
            audio = "energy-v1:" + "".join(str(int(b > a)) for a, b in zip(energies, energies[1:]))
    return "dhash-v1:" + ".".join(codes), audio


def sample(path, seconds):
    """Optional bounded decode to pipes only, never invoked by inventory checks."""
    def read(at, options):
        return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist",
                               "file,pipe", "-ss", str(at), "-i", str(path), *options, "pipe:1"],
                              capture_output=True, timeout=30, check=True).stdout
    frames = [read(seconds*t, ["-frames:v","1","-vf","scale=9:8,format=gray",
                               "-f","rawvideo"]) for t in (.2,.5,.8)]
    audio = read(0, ["-t","20","-map","0:a:0?","-vn","-ac","1","-ar","8000",
                     "-f","s16le"]) if has_audio(path) else None
    return fingerprints(frames, audio)


def has_audio(path):
    return bool(subprocess.run(["ffprobe","-v","error","-protocol_whitelist","file",
                                "-select_streams","a:0","-show_entries","stream=index",
                                "-of","csv=p=0",str(path)], capture_output=True,
                               timeout=20, check=True).stdout.strip())


class MediaIndex:
    """Additive SQLite side tables, using an explicitly supplied connection."""

    def __init__(self, db: sqlite3.Connection, *, initialize=True):
        self.db = db
        if not initialize:
            return
        for statement in (
            """CREATE TABLE IF NOT EXISTS media_identity(
            media_id TEXT PRIMARY KEY, sha256 TEXT UNIQUE, original_path TEXT,
            size_bytes INTEGER, duration_seconds REAL, width INTEGER, height INTEGER,
            fps REAL, video_fp TEXT, audio_fp TEXT, source TEXT, rights TEXT,
            quality REAL)""",
            """CREATE TABLE IF NOT EXISTS media_alias(
            media_id TEXT, path TEXT, PRIMARY KEY(media_id,path))""",
            """CREATE TABLE IF NOT EXISTS media_event(
            media_id TEXT, kind TEXT, reference TEXT, recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(media_id,kind,reference))""",
            """CREATE TABLE IF NOT EXISTS media_review(
            path TEXT PRIMARY KEY, historical_path TEXT, status TEXT, reason TEXT)""",
        ):
            db.execute(statement)

    def register(self, path, root, source, rights="UNKNOWN", scenes=(), probe_fn=None,
                 sample_fn=sample, aliases=()):
        if self.on_hold(safe_path(path, root)):
            raise ValueError("review required")
        if probe_fn is None:
            from stateverge.autonomous.media_probe import probe as probe_fn
        real = safe_path(path, root)
        sig = stamp(real)
        row = probe_fn(real)
        seconds = float(row.get("duration_sec", row.get("duration_seconds", 0)))
        w, h = row["width"], row["height"]
        if not row.get("probe_ok", True) or quality(w, h, seconds) != "AVAILABLE" or not sig[2]:
            raise ValueError("FILE_INVALID")
        sha = digest(real, sig)
        mid = "sha256:" + sha
        scores = [float(s["visual_quality"]) for s in scenes if "visual_quality" in s]
        score = statistics.mean(scores) if scores else None
        with self.db:
            if not self.db.execute("SELECT 1 FROM media_identity WHERE media_id=?", (mid,)).fetchone():
                v, a = sample_fn(real, seconds)
                self.db.execute("INSERT INTO media_identity VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                (mid, sha, str(path), sig[2], seconds, w, h, row.get("fps"),
                                 v, a, source, rights, score))
            if sig != stamp(real):
                raise OSError("changed during ingest")
            self.db.executemany("INSERT OR IGNORE INTO media_alias VALUES(?,?)",
                                [(mid, str(p)) for p in (path, real, *aliases)])
        return mid

    def record(self, mid, kind, reference):
        if kind not in ("USED", "PUBLISHED"):
            raise ValueError("invalid event")
        with self.db:
            if not self.db.execute("SELECT 1 FROM media_identity WHERE media_id=?", (mid,)).fetchone():
                raise KeyError(mid)
            self.db.execute("INSERT OR IGNORE INTO media_event(media_id,kind,reference) VALUES(?,?,?)",
                            (mid, kind, reference))

    def on_hold(self, real):
        for path, in self.db.execute("SELECT path FROM media_review WHERE status != 'AVAILABLE'"):
            if Path(path).resolve() == real:
                return True
        return False

    def protected(self):
        return {r[0] for r in self.db.execute(
            "SELECT DISTINCT sha256 FROM media_identity JOIN media_event USING(media_id)")}

    def health(self, clips_per_video, target=2):
        if clips_per_video < 1 or target < 1:
            raise ValueError("positive inventory requirements only")
        counts = Counter()
        broken = 0
        for path, old, state in self.db.execute("SELECT path,historical_path,status FROM media_review"):
            counts[state] += 1
            broken += int(not Path(path).is_file() or (bool(old) and not Path(old).is_file()))
        for mid, path, rights, used in self.db.execute(
                """SELECT m.media_id,original_path,rights,EXISTS(SELECT 1 FROM media_event e
                WHERE e.media_id=m.media_id) FROM media_identity m"""):
            missing = not Path(path).is_file()
            if missing:
                missing = not any(Path(alias).is_file() for alias, in self.db.execute(
                    "SELECT path FROM media_alias WHERE media_id=?", (mid,)))
            broken += int(missing)
            counts["USED" if used else "FILE_INVALID" if missing else
                   "AVAILABLE" if rights == "CLEARED" else "RIGHTS_HOLD"] += 1
        available = counts["AVAILABLE"]
        estimate = available // clips_per_video
        tasks = []
        if broken:
            tasks.append("RECONCILE_PATHS")
        if counts["LEGACY_UNVERIFIED"]:
            tasks.append("VERIFY_LEGACY")
        if estimate < target:
            tasks.append("SOURCE_CLEARED_LANDSCAPE")
        return dict(tasks=tasks, available=available, used=counts["USED"], unverified=counts["LEGACY_UNVERIFIED"],
                    invalid=counts["FILE_INVALID"]+counts["PORTRAIT"], duplicate=counts["DUPLICATE_BLOCKED"],
                    rights_hold=counts["RIGHTS_HOLD"], estimated_videos=estimate,
                    low=estimate < target, broken_paths=broken, path_warning=bool(broken),
                    replenish_clips=max(0, target*clips_per_video-available), render_retries=0)


def review_legacy(index, pairs, root, history, resolve):
    """Record only the review decision. Do not invent a SHA for a lost original."""
    with index.db:
        for candidate, old in pairs:
            real = safe_path(candidate, root)
            prior = Path(resolve(old))
            if real in history.paths or stamp(real)[:2] in history.inodes:
                state, reason = "DUPLICATE_BLOCKED", "history_identity"
            elif prior.is_file() and real.samefile(prior):
                state, reason = "DUPLICATE_BLOCKED", "migrated_identity"
            elif not prior.is_file():
                state, reason = "LEGACY_UNVERIFIED", "missing_reference"
            else:
                state, reason = "LEGACY_UNVERIFIED", "pending_comparison"
            index.db.execute("INSERT INTO media_review VALUES(?,?,?,?)",
                             (str(candidate), str(old), state, reason))


def inventory_report(database, clips_per_video, target=2):
    """Read only. Do not create a database or initialize schema on read."""
    path = Path(database).resolve(strict=True)
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        view = MediaIndex(conn, initialize=False)
        return view.health(clips_per_video, target)
    finally:
        conn.close()
