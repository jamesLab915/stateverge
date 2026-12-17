"""Rights verification for Public Domain Chinese Music candidates."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALLOWED_STATUSES = frozenset(
    {"VERIFIED_PUBLIC_DOMAIN", "LIKELY_PUBLIC_DOMAIN", "UNCERTAIN", "COPYRIGHTED"}
)
PRODUCTION_ALLOWED = frozenset({"VERIFIED_PUBLIC_DOMAIN"})


@dataclass
class RightsRecord:
    track_id: str
    original_title: str
    alternate_title: str = ""
    language: str = ""
    dialect: str = ""
    composer: str = ""
    lyricist: str = ""
    known_arranger: str = ""
    composition_year: int | None = None
    publication_year: int | None = None
    composer_death_year: int | None = None
    lyricist_death_year: int | None = None
    composition_status: str = "UNCERTAIN"
    lyrics_status: str = "UNCERTAIN"
    recording_status: str = "BLOCK_MODERN_RECORDING"
    source_url: str = ""
    source_type: str = ""
    public_domain_basis: str = ""
    jurisdiction: str = "US/EU/CN-life+70"
    confidence: float = 0.0
    allowed_use: list[str] = field(default_factory=list)
    blocked_use: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def overall_status(self) -> str:
        statuses = [self.composition_status, self.lyrics_status]
        if "COPYRIGHTED" in statuses:
            return "COPYRIGHTED"
        if "UNCERTAIN" in statuses:
            return "UNCERTAIN"
        if all(s == "VERIFIED_PUBLIC_DOMAIN" for s in statuses):
            return "VERIFIED_PUBLIC_DOMAIN"
        if "LIKELY_PUBLIC_DOMAIN" in statuses:
            return "LIKELY_PUBLIC_DOMAIN"
        return "UNCERTAIN"


def _life_plus_70_pd(death_year: int | None, *, now_year: int = 2026) -> bool:
    if death_year is None:
        return False
    return now_year >= death_year + 70


def _folk_traditional_basis(notes: str) -> bool:
    return bool(re.search(r"traditional|folk|ancient|no single composer", notes, re.I))


def verify_candidate(candidate: dict[str, Any]) -> RightsRecord:
    """Build RIGHTS_RECORD from discovery candidate. Default UNCERTAIN unless basis is explicit."""
    rec = RightsRecord(
        track_id=candidate["track_id"],
        original_title=candidate.get("original_title") or candidate.get("title", ""),
        alternate_title=candidate.get("alternate_title", ""),
        language=candidate.get("language", ""),
        dialect=candidate.get("dialect", ""),
        composer=candidate.get("composer", ""),
        lyricist=candidate.get("lyricist", ""),
        known_arranger=candidate.get("known_arranger", ""),
        composition_year=candidate.get("composition_year"),
        publication_year=candidate.get("publication_year"),
        composer_death_year=candidate.get("composer_death_year"),
        lyricist_death_year=candidate.get("lyricist_death_year"),
        source_url=candidate.get("source_url", ""),
        source_type=candidate.get("source_type", ""),
        public_domain_basis=candidate.get("public_domain_basis", ""),
        notes=candidate.get("notes", ""),
        blocked_use=[
            "modern_recording_as_master",
            "copy_modern_artist_performance",
            "copy_modern_arrangement",
            "copy_modern_MV",
        ],
    )

    basis = rec.public_domain_basis.lower()
    is_folk = candidate.get("source_type") == "traditional_folk" or _folk_traditional_basis(basis)

    if is_folk:
        rec.composition_status = "VERIFIED_PUBLIC_DOMAIN"
        rec.lyrics_status = "VERIFIED_PUBLIC_DOMAIN" if candidate.get("has_lyrics") else "VERIFIED_PUBLIC_DOMAIN"
        rec.confidence = 0.92
        rec.allowed_use = [
            "new_arrangement",
            "new_performance",
            "new_master",
            "melody_reinterpretation",
        ]
        rec.notes += " Traditional/folk work — no single modern composer claim."
    elif _life_plus_70_pd(rec.composer_death_year):
        rec.composition_status = "VERIFIED_PUBLIC_DOMAIN"
        rec.confidence = 0.85
        rec.allowed_use = ["new_arrangement", "new_performance", "new_master"]
        if rec.lyricist_death_year and _life_plus_70_pd(rec.lyricist_death_year):
            rec.lyrics_status = "VERIFIED_PUBLIC_DOMAIN"
        elif not candidate.get("has_lyrics") or candidate.get("instrumental_only"):
            rec.lyrics_status = "VERIFIED_PUBLIC_DOMAIN"
        elif candidate.get("lyrics_status_override"):
            rec.lyrics_status = candidate["lyrics_status_override"]
        elif _life_plus_70_pd(rec.lyricist_death_year):
            rec.lyrics_status = "VERIFIED_PUBLIC_DOMAIN"
        else:
            rec.lyrics_status = "UNCERTAIN"
            rec.confidence = 0.55
            rec.blocked_use.append("original_lyrics_until_verified")
    elif candidate.get("manual_status") in ALLOWED_STATUSES:
        rec.composition_status = candidate["manual_status"]
        rec.lyrics_status = candidate.get("lyrics_manual_status", candidate["manual_status"])
        rec.confidence = float(candidate.get("confidence", 0.5))
    else:
        rec.composition_status = "UNCERTAIN"
        rec.lyrics_status = "UNCERTAIN"
        rec.confidence = 0.3

    if candidate.get("likely_pd") and rec.overall_status() == "UNCERTAIN":
        rec.composition_status = "LIKELY_PUBLIC_DOMAIN"
        rec.confidence = max(rec.confidence, 0.6)

    rec.recording_status = "BLOCK_MODERN_RECORDING"
    return rec


def save_rights_record(rec: RightsRecord, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{rec.track_id}_rights.json"
    payload = rec.to_dict()
    payload["overall_status"] = rec.overall_status()
    payload["verified_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_rights_record(path: Path) -> RightsRecord:
    data = json.loads(path.read_text(encoding="utf-8"))
    fields = {f.name for f in RightsRecord.__dataclass_fields__.values()}  # type: ignore[attr-defined]
    return RightsRecord(**{k: v for k, v in data.items() if k in fields})
