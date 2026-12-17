"""Global MD5 deduplication for Suno inbox / library trees."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".aiff", ".aif"}
LEDGER = Path(__file__).resolve().parents[2] / "data/holiday_albums/_suno_md5_ledger.json"


def file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_audio_files(root: Path):
    if not root.is_dir():
        return
    for p in root.rglob("*"):
        if (
            p.is_file()
            and not p.name.startswith("._")
            and p.suffix.lower() in AUDIO_EXTS
        ):
            yield p


def scan_md5_index(root: Path) -> dict[str, Path]:
    """md5 -> first file path (stable order by path name)."""
    index: dict[str, Path] = {}
    for p in sorted(iter_audio_files(root), key=lambda x: str(x)):
        try:
            digest = file_md5(p)
        except OSError:
            continue
        index.setdefault(digest, p)
    return index


def global_hash_set(root: Path) -> set[str]:
    return set(scan_md5_index(root))


def save_ledger(root: Path, index: dict[str, Path] | None = None) -> Path:
    index = index or scan_md5_index(root)
    rows = {
        digest: {
            "path": str(path),
            "category": path.parent.name,
            "name": path.name,
        }
        for digest, path in sorted(index.items())
    }
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated": datetime.now(timezone.utc).isoformat(),
        "root": str(root),
        "count": len(rows),
        "hashes": rows,
    }
    LEDGER.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    return LEDGER


def category_seq_path(category: str, seq: int, ext: str) -> str:
    return f"{category}_{seq:03d}{ext.lower()}"


def renumber_category(cat_dir: Path, category: str) -> list[Path]:
    """Renumber canonical tracks cat_001..N without gaps."""
    pattern = re.compile(
        rf"^{re.escape(category)}_(\d{{3}})\.({'|'.join(ext.lstrip('.') for ext in AUDIO_EXTS)})$",
        re.IGNORECASE,
    )
    files = sorted(
        (f for f in cat_dir.iterdir() if f.is_file() and pattern.match(f.name)),
        key=lambda f: f.name,
    )
    out: list[Path] = []
    for i, src in enumerate(files, 1):
        dest = cat_dir / category_seq_path(category, i, src.suffix)
        if src != dest:
            if dest.exists():
                dest.unlink()
            src.rename(dest)
            out.append(dest)
        else:
            out.append(src)
    return out
