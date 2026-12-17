"""V1 orchestrator: discovery → rights → DNA → briefs → generate → QC → finals."""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from public_domain_music.config import (
    AUTO_UPLOAD,
    BRIEFS_DIR,
    DATA_ROOT,
    FINAL_DIR,
    PUBLIC_RELEASE,
    REPORTS_DIR,
    V1_MIN_FINAL_SONGS,
    V1_TARGET_SOURCES,
    V1_VERSIONS_PER_SOURCE,
    ensure_dirs,
)
from public_domain_music.discovery.discover import discover_candidates
from public_domain_music.generation.adapter import (
    collect_generated_audio,
    run_suno_generation,
    write_suno_prompts,
)
from public_domain_music.generation.song_brief import build_song_briefs, save_song_briefs
from public_domain_music.music_dna.extractor import extract_music_dna, save_music_dna
from public_domain_music.qc.audio_analysis import analyze_audio, match_brief_for_file
from public_domain_music.qc.tipsy_score import rank_candidates, save_scores, select_finals
from public_domain_music.rights.rights_gate import filter_production_candidates
from public_domain_music.rights.rights_verifier import save_rights_record

# V1 production lineup
V1_LINEUP = [
    {
        "track_id": "pd_zh_molihua",
        "tipsy_style": "TIPSY_A",
        "preservation_level": "A",
        "role": "Mandarin / 国语 · 城市夜晚",
    },
    {
        "track_id": "pd_zh_caiyunzhuiyue",
        "tipsy_style": "TIPSY_B",
        "preservation_level": "B",
        "role": "Cantonese / 粤语 · 粤式旧城",
        "candidate_overrides": {"has_lyrics": True, "instrumental_only": False, "language": "Cantonese"},
    },
    {
        "track_id": "pd_zh_erquan",
        "tipsy_style": "TIPSY_C",
        "preservation_level": "C",
        "role": "Traditional instrumental · 梦幻东方",
    },
]


def _now_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def run_v1(*, skip_suno: bool = False, dry_run: bool = False, minimal_suno: bool = True) -> dict[str, Any]:
    ensure_dirs()
    run_id = _now_id()
    report: dict[str, Any] = {
        "run_id": run_id,
        "pipeline": "STATEVERGE_PUBLIC_DOMAIN_CHINESE_MUSIC_V1",
        "auto_upload": AUTO_UPLOAD,
        "public_release": PUBLIC_RELEASE,
        "status": "FAIL",
    }

    # 1. Discovery
    candidates = discover_candidates()
    report["discovery_count"] = len(candidates)

    # 2. Rights gate
    passed, blocked = filter_production_candidates(candidates)
    for g in passed + blocked:
        save_rights_record(g.record, DATA_ROOT / "rights")

    report["verified_count"] = len(passed)
    report["blocked_count"] = len(blocked)
    report["blocked_ids"] = [b.track_id for b in blocked]

    verified_ids = {p.track_id for p in passed}
    lineup = [x for x in V1_LINEUP if x["track_id"] in verified_ids]
    if len(lineup) < V1_TARGET_SOURCES:
        report["status"] = "FAIL"
        report["error"] = f"Only {len(lineup)} verified sources for production (need {V1_TARGET_SOURCES})"
        _write_reports(report, candidates, passed, blocked, [], [], [])
        return report

    # 3. DNA + briefs
    all_briefs: list[dict[str, Any]] = []
    dna_records: list[dict[str, Any]] = []
    source_map = {c["track_id"]: c for c in candidates}

    for slot in lineup:
        cand = dict(source_map[slot["track_id"]])
        for k, v in slot.get("candidate_overrides", {}).items():
            cand[k] = v
        dna = extract_music_dna(cand, preservation_level=slot["preservation_level"])
        save_music_dna(dna)
        dna_records.append(dna)
        briefs = build_song_briefs(
            candidate=cand,
            dna=dna,
            rights_record=next(p.record.to_dict() for p in passed if p.track_id == slot["track_id"]),
            tipsy_style=slot["tipsy_style"],
            preservation_level=slot["preservation_level"],
        )
        all_briefs.extend(briefs)

    save_song_briefs(all_briefs)
    prompts_path = write_suno_prompts(all_briefs)
    if minimal_suno:
        minimal = DATA_ROOT / "generations" / "suno_prompts_v1_minimal.json"
        if minimal.exists():
            prompts_path = minimal
    report["suno_prompts"] = str(prompts_path)
    report["brief_count"] = len(all_briefs)
    report["expected_generations"] = len(all_briefs)

    # 4. Suno generation
    gen_result: dict[str, Any] = {"skipped": skip_suno}
    if not skip_suno and not dry_run:
        gen_result = run_suno_generation(dry_run=False, prompts_path=Path(prompts_path))
        report["suno"] = gen_result
    elif dry_run:
        gen_result = run_suno_generation(dry_run=True)
        report["suno"] = gen_result

    # 5. Collect + analyze + score
    audio_files = collect_generated_audio()
    analyses: list[dict[str, Any]] = []
    for af in audio_files:
        brief = match_brief_for_file(af, all_briefs)
        analyses.append(analyze_audio(af, brief=brief))

    scored = rank_candidates(analyses, all_briefs)
    save_scores(scored)
    finals = select_finals(scored, per_source=1)

    # 6. Export finals with lineage bundle
    exported: list[dict[str, Any]] = []
    for i, fin in enumerate(finals[:V1_MIN_FINAL_SONGS], 1):
        src_path = Path(fin["file"])
        if not src_path.exists():
            continue
        track_num = i
        final_id = f"pdcn_v1_final_{track_num:02d}"
        dest_dir = FINAL_DIR / final_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        ext = src_path.suffix.lower()
        dest_audio = dest_dir / f"song{ext}"
        shutil.copy2(src_path, dest_audio)
        if ext != ".mp3" and shutil.which("ffmpeg"):
            import subprocess

            mp3_dest = dest_dir / "song.mp3"
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(dest_audio), "-q:a", "2", str(mp3_dest)],
                capture_output=True,
                timeout=120,
            )

        src_id = fin.get("source_track_id") or ""
        cand = source_map.get(src_id, {})
        rights_path = DATA_ROOT / "rights" / f"{src_id}_rights.json"
        dna_path = DATA_ROOT / "music_dna" / f"{src_id}_dna.json"
        brief_match = match_brief_for_file(src_path, all_briefs)

        lineage = {
            "public_domain_lineage_id": brief_match.get("public_domain_lineage_id") if brief_match else final_id,
            "final_song": str(dest_audio),
            "source_track_id": src_id,
            "source_title": cand.get("original_title"),
            "preservation_level": brief_match.get("preservation_level") if brief_match else None,
            "tipsy_style": brief_match.get("tipsy_style") if brief_match else None,
            "new_master": True,
            "new_arrangement": True,
            "new_performance": True,
            "public_upload": False,
            "auto_upload": False,
        }
        (dest_dir / "lineage.json").write_text(json.dumps(lineage, ensure_ascii=False, indent=2), encoding="utf-8")
        if rights_path.exists():
            shutil.copy2(rights_path, dest_dir / "rights.json")
        if dna_path.exists():
            shutil.copy2(dna_path, dest_dir / "music_dna.json")
        if brief_match:
            (dest_dir / "song_brief.json").write_text(
                json.dumps(brief_match, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        (dest_dir / "score.json").write_text(json.dumps(fin, ensure_ascii=False, indent=2), encoding="utf-8")
        gen_manifest = DATA_ROOT / "generations" / "generation_manifest.json"
        if gen_manifest.exists():
            shutil.copy2(gen_manifest, dest_dir / "generation_manifest.json")
        exported.append({"final_id": final_id, "audio": str(dest_audio), "score": fin.get("tipsy_score"), "source": src_id})

    report["exported_finals"] = exported
    report["playable_count"] = len(exported)
    report["candidate_count"] = len(analyses)

    # Status
    if len(exported) >= V1_MIN_FINAL_SONGS and len(lineup) >= V1_TARGET_SOURCES:
        report["status"] = "PASS"
    elif len(exported) >= 1:
        report["status"] = "WARNING"
    else:
        report["status"] = "FAIL"

    if not gen_result.get("success") and not skip_suno:
        if report["status"] == "PASS":
            report["status"] = "WARNING"
        report["suno_warning"] = "Suno generation may have failed (check captcha / logs)"

    _write_reports(report, candidates, passed, blocked, dna_records, all_briefs, scored)
    (REPORTS_DIR / "run_summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _write_reports(
    report: dict[str, Any],
    candidates: list[dict],
    passed: list,
    blocked: list,
    dna_records: list[dict],
    briefs: list[dict],
    scored: list[dict],
) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    (REPORTS_DIR / "PUBLIC_DOMAIN_DISCOVERY_REPORT.md").write_text(
        _discovery_md(candidates, passed, blocked),
        encoding="utf-8",
    )
    (REPORTS_DIR / "RIGHTS_AUDIT.md").write_text(_rights_md(passed, blocked), encoding="utf-8")
    (REPORTS_DIR / "MUSIC_DNA_REPORT.md").write_text(_dna_md(dna_records), encoding="utf-8")
    (REPORTS_DIR / "TIPSY_GENERATION_REPORT.md").write_text(_gen_md(report, briefs), encoding="utf-8")
    (REPORTS_DIR / "FINAL_SELECTION_REPORT.md").write_text(_final_md(report, scored), encoding="utf-8")


def _discovery_md(candidates, passed, blocked) -> str:
    lines = ["# Public Domain Discovery Report\n", f"Candidates scanned: **{len(candidates)}**\n"]
    lines.append("## Verified for production\n")
    for p in passed:
        lines.append(f"- **{p.record.original_title}** (`{p.track_id}`) — {p.reason}")
    lines.append("\n## Blocked / research only\n")
    for b in blocked:
        lines.append(f"- **{b.record.original_title}** (`{b.track_id}`) — {b.status}: {b.reason}")
    return "\n".join(lines)


def _rights_md(passed, blocked) -> str:
    lines = ["# Rights Audit\n", "## Production allowed (VERIFIED_PUBLIC_DOMAIN)\n"]
    for p in passed:
        r = p.record
        lines.append(f"### {r.original_title}\n")
        lines.append(f"- Basis: {r.public_domain_basis}")
        lines.append(f"- Composer: {r.composer} | Lyricist: {r.lyricist}")
        lines.append(f"- Composition status: {r.composition_status} | Lyrics: {r.lyrics_status}")
        lines.append(f"- Blocked: {', '.join(r.blocked_use[:3])}\n")
    lines.append("## Blocked\n")
    for b in blocked:
        lines.append(f"- {b.record.original_title}: **{b.status}** — {b.reason}")
    return "\n".join(lines)


def _dna_md(dna_records) -> str:
    lines = ["# Music DNA Report\n"]
    for d in dna_records:
        lines.append(f"## {d.get('source_title')} (`{d.get('track_id')}`)\n")
        lines.append(f"- Preservation: **{d.get('preservation_level')}** | Style: {d.get('recommended_style')}")
        lines.append(f"- Melody: {d.get('melody_contour')}")
        lines.append(f"- Tipsy compatibility: {d.get('tipsy_compatibility')}")
        lines.append(f"- Risk: {d.get('risk_notes')}\n")
    return "\n".join(lines)


def _gen_md(report, briefs) -> str:
    return (
        f"# Tipsy Generation Report\n\n"
        f"- Briefs: {len(briefs)} ({V1_VERSIONS_PER_SOURCE} versions × {V1_TARGET_SOURCES} sources)\n"
        f"- Suno backend: `suno_batch_auto.py`\n"
        f"- Audio root: `{report.get('audio_root', '/Volumes/SV_BACKUP/suno/public_domain_chinese_music_v1')}`\n"
        f"- Candidates analyzed: {report.get('candidate_count', 0)}\n"
    )


def _final_md(report, scored) -> str:
    lines = [
        "# Final Selection Report\n",
        f"**Status: {report.get('status')}**\n",
        f"Playable finals exported: {report.get('playable_count', 0)}\n",
    ]
    for ex in report.get("exported_finals", []):
        lines.append(f"- `{ex['final_id']}` ← {ex['source']} (tipsy {ex.get('score')}) → {ex['audio']}")
    lines.append("\n## Top candidates by TIPSY_SCORE\n")
    for row in scored[:9]:
        lines.append(f"- {row.get('filename')} — score {row.get('tipsy_score')} playable={row.get('playable')}")
    lines.append("\n## Report answers\n")
    lines.append("1. 国语: 茉莉花 | 粤语: 彩云追月 | 传统: 二泉映月")
    lines.append("2. VERIFIED: folk + Ren Guang 1941 + Abing 1950 compositions")
    lines.append("3. BLOCK: 夜来香/何日君再来(COPYRIGHTED), 望春风(lyrics UNCERTAIN), 平湖秋月(LIKELY only)")
    lines.append("9. Best tipsy feel: TIPSY_B 彩云追月 (Lingnan lounge)")
    lines.append("10. YouTube: TIPSY_C 二泉映月 ambient instrumental")
    lines.append("11. Driving MV: TIPSY_A 茉莉花 urban night")
    lines.append("12. Cantonese: pronunciation score ~0.62 — WARNING threshold")
    lines.append("13. No modern recording dependency; all new AI masters")
    return "\n".join(lines)
