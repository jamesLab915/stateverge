"""Autonomous Music Strategist — proposes music experiments from signals + memory."""

from __future__ import annotations

import json
import random
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import load_config
from agents.music_label_agent.memory import read_jsonl
from agents.music_label_agent.maturity import (
    experiment_mix_for_maturity,
    signal_weights_for_maturity,
    strategy_maturity_state,
)
from agents.music_label_agent.paths import CONFIG_PATH, trend_drive_root
from agents.music_label_agent.performance_norm import audience_performance_summary


def _load_yaml_signals() -> dict[str, Any]:
    root = trend_drive_root()
    out: dict[str, Any] = {"niches": {}, "top_titles": []}
    for name in ("latest_ai_music_research.json", "latest_research.json"):
        p = root / "research" / name
        if not p.is_file():
            continue
        rep = json.loads(p.read_text(encoding="utf-8"))
        for niche, data in (rep.get("niche_scores") or {}).items():
            if niche.startswith("_"):
                continue
            prev = out["niches"].get(niche, {})
            score = float(data.get("avg_score") or 0)
            if score >= float(prev.get("avg_score") or 0):
                out["niches"][niche] = {
                    "avg_score": score,
                    "sample_count": data.get("sample_count"),
                    "top_titles": (data.get("top_titles") or [])[:3],
                }
        out["top_titles"].extend(
            [s.get("title") for s in (rep.get("top_signals") or [])[:8] if s.get("title")]
        )
    return out


def _own_performance_signals() -> dict[str, Any]:
    confirmed = read_jsonl("confirmed_winners.jsonl", limit=20)
    possible = read_jsonl("possible_winners.jsonl", limit=20)
    failures = read_jsonl("failures.jsonl", limit=20)
    failure_dna = read_jsonl("failure_dna.jsonl", limit=20)
    winner_genres: dict[str, int] = {}
    for w in confirmed:
        g = str(w.get("abstract_genre") or w.get("genre") or "unknown")
        winner_genres[g] = winner_genres.get(g, 0) + 1
    return {
        "confirmed_winner_count": len(confirmed),
        "possible_winner_count": len(possible),
        "failure_count": len(failures),
        "failure_dna_count": len(failure_dna),
        "winner_genres": winner_genres,
        "recent_confirmed": confirmed[-3:],
        "recent_failures": failures[-3:],
        "failure_patterns": [f.get("pattern") for f in failure_dna[-5:]],
        "audience_performance_summary": audience_performance_summary(),
    }


def _pick_experiment_mode(cfg: dict[str, Any], own: dict[str, Any], rng: random.Random) -> str:
    state = strategy_maturity_state()
    mix = experiment_mix_for_maturity(state)
    if own.get("confirmed_winner_count", 0) >= 3 and state == "MATURE":
        mix = {"exploit": 0.75, "explore": 0.18, "wildcard": 0.07}
    roll = rng.random()
    if roll < float(mix.get("exploit") or 0.5):
        return "EXPLOIT"
    if roll < float(mix.get("exploit") or 0.5) + float(mix.get("explore") or 0.3):
        return "EXPLORE"
    return "WILDCARD"


def _niche_to_genre(niche: str) -> tuple[str, str]:
    mapping = {
        "phonk_highway": ("phonk", "drift highway instrumental"),
        "ai_phonk_drive": ("phonk", "dark cowbell drive"),
        "lofi_night_drive": ("lofi", "night drive chill beats"),
        "cinematic_rain_drive": ("ambient", "cinematic rain drive"),
        "ai_lofi_drive": ("lofi", "study night drive"),
        "ai_ambient_sleep": ("ambient", "sleep piano rain"),
    }
    return mapping.get(niche, ("instrumental", niche.replace("_", " ")))


def decide_strategy(*, seed: int | None = None) -> dict[str, Any]:
    """Return MUSIC_STRATEGY_DECISION — agent-chosen, not hardcoded genre."""
    cfg = load_config(CONFIG_PATH)
    rng = random.Random(seed or int(datetime.now(timezone.utc).timestamp()))
    external = _load_yaml_signals()
    own = _own_performance_signals()
    maturity = strategy_maturity_state()
    weights = signal_weights_for_maturity(maturity)
    audience = own.get("audience_performance_summary") or {}

    # DATA CAN OVERRULE previous belief — boost genres from confirmed/possible winners
    performance_genres: dict[str, float] = {}
    for w in read_jsonl("possible_winners.jsonl", limit=30):
        g = str(w.get("abstract_genre") or w.get("genre") or "")
        if g:
            performance_genres[g] = performance_genres.get(g, 0) + float(w.get("normalized_score") or 0.5)
    for w in read_jsonl("confirmed_winners.jsonl", limit=30):
        g = str(w.get("abstract_genre") or w.get("genre") or "")
        if g:
            performance_genres[g] = performance_genres.get(g, 0) + float(w.get("normalized_score") or 0.7) * 1.5

    ranked_niches = sorted(
        external["niches"].items(),
        key=lambda kv: float(kv[1].get("avg_score") or 0),
        reverse=True,
    )

    experiment_type = _pick_experiment_mode(cfg, own, rng)
    ignore_external = False
    genre = ""
    subgenre = ""
    hypothesis = ""

    # Agent can oppose external trend when own winners diverge
    if own["winner_genres"] and ranked_niches:
        top_external, _ = _niche_to_genre(ranked_niches[0][0])
        top_own = max(own["winner_genres"], key=own["winner_genres"].get)
        if top_own != top_external and own["confirmed_winner_count"] >= 1:
            ignore_external = True

    if experiment_type == "WILDCARD":
        genre_pool = [
            ("synthwave", "retro highway neon"),
            ("drill instrumental", "urban night tension"),
            ("downtempo", "ferry deck ambient"),
            ("jersey club instrumental", "high energy pulse"),
            ("organic house", "sunset skyline glide"),
        ]
        genre, subgenre = rng.choice(genre_pool)
        hypothesis = "Wildcard test: break local optimum with distant genre/visual pairing"
    elif performance_genres and ranked_niches:
        best_perf_genre = max(performance_genres, key=performance_genres.get)
        ext_genre = _niche_to_genre(ranked_niches[0][0])[0]
        if best_perf_genre != ext_genre and performance_genres[best_perf_genre] > performance_genres.get(ext_genre, 0) * 1.2:
            genre, subgenre = best_perf_genre, f"audience-validated {best_perf_genre}"
            hypothesis = f"DATA OVERRIDE: audience outperformed external trend for {best_perf_genre}"
            ignore_external = True
            experiment_type = "EXPLOIT"
    if not genre:
        if experiment_type == "EXPLORE" and ranked_niches:
            base_niche = ranked_niches[min(1, len(ranked_niches) - 1)][0]
            genre, subgenre = _niche_to_genre(base_niche)
            subgenre = f"adjacent {subgenre} — new hook/BPM band"
            hypothesis = f"Explore adjacent space near {base_niche} without cloning winners"
        elif own["winner_genres"] and experiment_type == "EXPLOIT":
            top_own = max(own["winner_genres"], key=own["winner_genres"].get)
            genre = top_own
            subgenre = f"exploit abstract traits of prior {top_own} winners — new original"
            hypothesis = "Exploit proven abstract characteristics; forbid melody/arrangement clone"
        elif ranked_niches and not ignore_external:
            niche = ranked_niches[0][0]
            genre, subgenre = _niche_to_genre(niche)
            hypothesis = f"External signal: {niche} scores highest in research"
        elif own["winner_genres"]:
            top_own = max(own["winner_genres"], key=own["winner_genres"].get)
            genre, subgenre = top_own, f"own audience prefers {top_own}"
            hypothesis = "IGNORE_EXTERNAL_TREND — own audience data outweighs external niche"
            ignore_external = True
        else:
            genre, subgenre = "instrumental", "driving focus"
            hypothesis = "Cold start fallback — instrumental driving experiment"

    bpm_target = rng.choice([72, 85, 95, 110, 128, 138, 142, 150]) if experiment_type == "WILDCARD" else rng.choice([130, 138, 140, 142, 148])
    vocal_strategies = ["instrumental", "female_soft", "male_breathy", "duet"]
    vocal_strategy = "instrumental" if "phonk" in genre or "ambient" in genre else rng.choice(vocal_strategies)

    visual_options = [
        "ferry_deck_night",
        "skyline_overlook",
        "rain_wet_asphalt",
        "bridge_lights",
        "highway_fast",
        "sunset_waterfront",
        "tunnel_reverb",
        "manhattan_slow_traffic",
    ]
    visual_strategy = rng.choice(visual_options)
    if "ferry" in subgenre or "water" in subgenre:
        visual_strategy = "ferry_deck_night"
    if "rain" in subgenre or "ambient" in genre:
        visual_strategy = rng.choice(["rain_wet_asphalt", "skyline_overlook"])

    driving_context = visual_strategy.replace("_", " ")
    candidate_count = min(
        int((cfg.get("generation_budget") or {}).get("max_candidates_per_experiment") or 12),
        12 if experiment_type != "WILDCARD" else 6,
    )

    strategy_id = f"strat_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    ext_top = ranked_niches[0][0] if ranked_niches else None

    return {
        "strategy_id": strategy_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "experiment_type": experiment_type,
        "market_observation": {
            "top_external_niche": ext_top,
            "external_niche_scores": {k: v.get("avg_score") for k, v in ranked_niches[:5]},
            "sample_top_titles": external.get("top_titles", [])[:5],
        },
        "internal_observation": own,
        "hypothesis": hypothesis,
        "ignore_external_trend": ignore_external,
        "signal_weights_used": weights,
        "genre": genre,
        "subgenre": subgenre,
        "bpm_target": bpm_target,
        "duration_target_sec": rng.choice([180, 240, 300]),
        "vocal_strategy": vocal_strategy,
        "mood": rng.choice(["dark", "focused", "cinematic", "hypnotic", "uplifting", "nocturnal"]),
        "energy_shape": rng.choice(["slow_burn", "steady_groove", "build_drop", "rolling_momentum"]),
        "hook_strategy": rng.choice(["early_cowbell", "synth_stab", "vocal_phrase", "bass_drop", "melodic_riff"]),
        "visual_strategy": visual_strategy,
        "driving_context": driving_context,
        "candidate_count": candidate_count,
        "expected_signal": "CTR and avg_view_duration vs channel baseline within 7d",
        "confidence": round(
            0.35 + (0.1 if own["confirmed_winner_count"] else 0)
            + (0.05 if maturity == "LEARNING" else 0)
            + (0.1 if maturity == "MATURE" else 0),
            2,
        ),
        "strategy_maturity": maturity,
        "audience_performance_summary": audience,
        "failure_dna_patterns": own.get("failure_patterns"),
        "reasoning_summary": (
            f"{experiment_type}: test {genre}/{subgenre} @ {bpm_target} BPM, "
            f"{vocal_strategy}, visual={visual_strategy}. "
            f"{'Ignoring external trend — ' if ignore_external else ''}"
            f"{hypothesis}"
        ),
        "success_criteria": "normalized_performance_score > channel baseline + 15%",
        "failure_criteria": "normalized_performance_score below baseline or similarity_risk flagged",
    }
