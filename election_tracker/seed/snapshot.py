"""Raw source snapshots: download (opt-in), manifest with sha256 + retrieved_at, source registration.

Only official / openly licensed endpoints are listed. Each is a single polite GET of a file the
publisher offers for download; no crawling.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from ..config import PACKAGE_DIR, RAW_DIR

SNAPSHOT_FILES = {
    "senate_senators_cfm.xml": {
        "source_id": "senate_gov_senators_xml",
        "name": "U.S. Senate — Senators contact information XML (party, state, class)",
        "publisher": "U.S. Senate",
        "url": "https://www.senate.gov/general/contact_information/senators_cfm.xml",
        "source_type": "official_government",
        "license_note": "U.S. federal government work — public domain. Published by the Senate for reuse.",
    },
    "senate_party_division.html": {
        "source_id": "senate_gov_party_division",
        "name": "U.S. Senate — Party Division",
        "publisher": "U.S. Senate Historical Office",
        "url": "https://www.senate.gov/history/partydiv.htm",
        "source_type": "official_government",
        "license_note": "U.S. federal government work — public domain.",
    },
    "senate_democrats_members.html": {
        "source_id": "senate_democrats_members",
        "name": "Senate Democrats — Members (caucus roster)",
        "publisher": "Senate Democratic Caucus",
        "url": "https://www.democrats.senate.gov/members",
        "source_type": "official_government",
        "license_note": "Official caucus site; used only to confirm caucus membership of independents.",
    },
    "clerk_house_MemberData.xml": {
        "source_id": "clerk_house_memberdata_xml",
        "name": "Office of the Clerk, U.S. House — MemberData XML",
        "publisher": "Office of the Clerk, U.S. House of Representatives",
        "url": "https://clerk.house.gov/xml/lists/MemberData.xml",
        "source_type": "official_government",
        "license_note": "U.S. federal government work — public domain. Published by the Clerk for reuse.",
    },
    "nga_governors.html": {
        "source_id": "nga_current_governors",
        "name": "National Governors Association — Current Governors",
        "publisher": "National Governors Association",
        "url": "https://www.nga.org/governors/",
        "source_type": "nonprofit",
        "license_note": "Names only (facts). robots.txt allows; Crawl-delay 10 — single page fetch. "
                        "Page does not list party affiliation.",
    },
    "mit_1976-2024-president.csv": {
        "source_id": "mit_medsl_president_1976_2024",
        "name": "MIT Election Data and Science Lab — U.S. President 1976–2024 (state level)",
        "publisher": "MIT Election Data and Science Lab, Harvard Dataverse doi:10.7910/DVN/42MVDX",
        "url": "https://dataverse.harvard.edu/api/access/datafile/13887042",
        "source_type": "academic",
        "license_note": "CC0 1.0 (public domain dedication). Cite: MIT Election Data and Science Lab, "
                        "'U.S. President 1976–2024', Harvard Dataverse, doi:10.7910/DVN/42MVDX.",
    },
    "mit_sources-president.tab": {
        "source_id": "mit_medsl_president_sources",
        "name": "MIT Election Lab — per-state official source list for presidential returns",
        "publisher": "MIT Election Data and Science Lab",
        "url": "https://dataverse.harvard.edu/api/access/datafile/4304791",
        "source_type": "academic",
        "license_note": "CC0 1.0.",
    },
    "mit_dataset_metadata.json": {
        "source_id": "mit_medsl_president_metadata",
        "name": "Harvard Dataverse metadata for doi:10.7910/DVN/42MVDX",
        "publisher": "Harvard Dataverse",
        "url": "https://dataverse.harvard.edu/api/datasets/:persistentId/?persistentId=doi:10.7910/DVN/42MVDX",
        "source_type": "academic",
        "license_note": "Metadata, CC0.",
    },
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_manifest(snapshot_dir: Path, retrieved_at: str | None = None) -> dict:
    manifest = {}
    for fname, meta in SNAPSHOT_FILES.items():
        p = snapshot_dir / fname
        if not p.exists():
            continue
        ts = retrieved_at or datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        manifest[fname] = {**meta, "retrieved_at": ts, "sha256": sha256(p)}
    (snapshot_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


def load_manifest(snapshot_dir: Path) -> dict:
    mf = snapshot_dir / "manifest.json"
    return json.loads(mf.read_text()) if mf.exists() else write_manifest(snapshot_dir)


def fetch_snapshot(date_label: str | None = None) -> Path:
    """Download a fresh snapshot of every SNAPSHOT_FILES entry into data/raw/<date>/."""
    label = date_label or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out = RAW_DIR / label
    out.mkdir(parents=True, exist_ok=True)
    for fname, meta in SNAPSHOT_FILES.items():
        req = urllib.request.Request(meta["url"], headers={"User-Agent": "StateVerge-ElectionTracker/1.0 (research)"})
        with urllib.request.urlopen(req, timeout=60) as r, open(out / fname, "wb") as f:
            f.write(r.read())
    write_manifest(out, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    return out


def register_snapshot_sources(conn, snapshot_dir: Path, suffix: str) -> dict[str, str]:
    """Insert one `sources` row per snapshot file. Returns {filename: source_id}."""
    from ..db import upsert
    ids = {}
    for fname, m in load_manifest(snapshot_dir).items():
        sid = f"{m['source_id']}_{suffix}"
        upsert(conn, "sources", {
            "source_id": sid, "name": m["name"], "publisher": m["publisher"], "url": m["url"],
            "source_type": m["source_type"], "license_note": m["license_note"],
            "retrieved_at": m["retrieved_at"], "sha256": m["sha256"],
            "local_path": str((snapshot_dir / fname).relative_to(PACKAGE_DIR)), "notes": None,
        }, ["source_id"])
        ids[fname] = sid
    return ids
