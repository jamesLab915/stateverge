#!/usr/bin/env python3
"""Curate 4 core StateVerge Music 国语 YouTube playlists from the 300-song registry."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
REGISTRY = Path("/Volumes/SV_CACHE/stateverge_music_v3_zh_cache/registry.json")
LEDGER = Path("/Volumes/SV_CACHE/stateverge_music_zh_channel_auto/ledger/mv_publish_ledger.json")
OUT_DIR = REPO / "data" / "youtube_music_zh_playlists"
CONFIG_OUT = REPO / "config" / "stateverge_music_zh_playlists_v1.json"

SCENE_ZH = {
    "rainy_window": "雨夜窗边",
    "midnight_city": "午夜城市",
    "ferry_journey": "渡轮旅程",
    "ocean_waves": "海浪岸边",
    "empty_highway": "空旷公路",
    "airport_goodbye": "机场告别",
    "sunrise_beach": "日出海滩",
    "sunset_skyline": "日落天际",
    "quiet_cafe": "安静咖啡馆",
    "mountain_view": "山间远眺",
    "train_station": "车站离别",
    "long_distance_relationship": "远距离思念",
    "snowy_evening": "雪夜街灯",
    "city_after_rain": "雨后城市",
    "rooftop_night": "屋顶夜色",
}

PLAYLIST_SPECS: list[dict[str, Any]] = [
    {
        "id": "rainy_window_farewell",
        "slug": "rainy-window",
        "title_zh": "雨夜窗边",
        "youtube_title": "雨夜窗边 · 国语情歌 20 首 · 想念一个人的歌单",
        "voice_target": {"James-SV": 8, "Fiona-SV": 12},
        "genre_priority": ["sad_love", "breakup", "missing_you", "lonely_night", "nostalgia"],
        "genre_forbidden": [],
        "scene_targets": {
            "rainy_window": 4,
            "rooftop_night": 3,
            "long_distance_relationship": 4,
            "train_station": 3,
            "airport_goodbye": 3,
            "quiet_cafe": 3,
        },
        "emotion_phases": [
            ("opening", ("reflective", "peaceful", "nostalgic")),
            ("core", ("heartbroken", "lonely", "romantic", "nostalgic")),
            ("release", ("healing", "hopeful", "reflective")),
            ("closing", ("peaceful", "grateful", "hopeful")),
        ],
        "phase_sizes": [5, 7, 5, 3],
    },
    {
        "id": "midnight_city_insomnia",
        "slug": "midnight-city",
        "title_zh": "午夜城市",
        "youtube_title": "午夜城市 · 失眠时的国语陪伴 20 首 · 夜晚的歌",
        "voice_target": {"James-SV": 13, "Fiona-SV": 7},
        "genre_priority": ["night_drive", "ambient", "lonely_night", "piano", "cinematic"],
        "genre_forbidden": ["sad_love", "breakup"],
        "scene_targets": {
            "midnight_city": 5,
            "empty_highway": 3,
            "rooftop_night": 3,
            "ferry_journey": 3,
            "quiet_cafe": 3,
            "long_distance_relationship": 3,
        },
        "first_genre": "piano",
        "emotion_phases": [
            ("opening", ("peaceful", "reflective")),
            ("core", ("peaceful", "lonely", "reflective", "nostalgic")),
            ("closing", ("peaceful", "grateful", "hopeful")),
        ],
        "phase_sizes": [4, 12, 4],
    },
    {
        "id": "ferry_farewell_journey",
        "slug": "ferry-farewell",
        "title_zh": "渡轮告别",
        "youtube_title": "渡轮告别 · 国语原创 20 首 · 关于远行和想念",
        "voice_target": {"James-SV": 10, "Fiona-SV": 10},
        "genre_priority": ["missing_you", "nostalgia", "sad_love", "emotional_pop", "acoustic"],
        "genre_forbidden": [],
        "scene_targets": {
            "ferry_journey": 4,
            "airport_goodbye": 4,
            "train_station": 3,
            "empty_highway": 3,
            "long_distance_relationship": 3,
            "ocean_waves": 3,
        },
        "emotion_phases": [
            ("departure", ("reflective", "nostalgic", "romantic")),
            ("parting", ("heartbroken", "lonely", "nostalgic")),
            ("distance", ("lonely", "reflective", "nostalgic")),
            ("acceptance", ("hopeful", "peaceful", "grateful")),
        ],
        "phase_sizes": [4, 6, 6, 4],
    },
    {
        "id": "open_road_forward",
        "slug": "open-road",
        "title_zh": "空旷公路",
        "youtube_title": "空旷公路 · 一个人的远方 · 国语治愈 20 首",
        "voice_target": {"James-SV": 11, "Fiona-SV": 9},
        "genre_priority": ["night_drive", "inspirational", "healing", "dream_pop", "cinematic"],
        "genre_forbidden": ["breakup"],
        "scene_targets": {
            "empty_highway": 5,
            "sunrise_beach": 3,
            "mountain_view": 3,
            "ocean_waves": 3,
            "ferry_journey": 3,
            "rooftop_night": 3,
        },
        "emotion_phases": [
            ("dawn", ("hopeful", "peaceful", "uplifting")),
            ("drive", ("hopeful", "uplifting", "healing", "grateful")),
            ("peak", ("uplifting", "hopeful", "grateful")),
            ("rest", ("peaceful", "grateful", "hopeful")),
        ],
        "phase_sizes": [4, 8, 5, 3],
    },
]


def parse_vocal(prompt: str) -> str:
    p = prompt.lower()
    if "duet" in p:
        return "duet"
    if "female" in p or "breathy female" in p or "soft female" in p:
        return "Fiona-SV"
    if "male" in p:
        return "James-SV"
    return "James-SV"


def parse_emotion(prompt: str) -> str:
    m = re.search(r"emotion: (\w+)", prompt)
    return m.group(1) if m else ""


def load_registry() -> list[dict[str, Any]]:
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    songs = []
    for e in data.get("entries") or []:
        prompt = str(e.get("suno_prompt") or "")
        scene = str(e.get("scene") or "")
        songs.append(
            {
                "track_id": e.get("track_id"),
                "title": e.get("title"),
                "genre": e.get("genre"),
                "scene": scene,
                "scene_zh": SCENE_ZH.get(scene, scene),
                "emotion": parse_emotion(prompt),
                "vocal": parse_vocal(prompt),
                "suno_prompt": prompt,
                "thumbnail_text": e.get("thumbnail_text"),
            }
        )
    return songs


def load_youtube_index() -> dict[str, str]:
    out: dict[str, str] = {}
    if not LEDGER.is_file():
        return out
    data = json.loads(LEDGER.read_text(encoding="utf-8"))
    for row in (data.get("entries") or {}).values():
        title = str(row.get("song_title") or row.get("public_title") or "").strip()
        vid = str(row.get("youtube_video_id") or "").strip()
        if title and vid:
            out[title] = vid
    return out


def score_song(
    song: dict[str, Any],
    spec: dict[str, Any],
    scene_count: dict[str, int] | None = None,
) -> float:
    if song.get("genre") in spec.get("genre_forbidden") or []:
        return -1e9
    score = 0.0
    gp = spec.get("genre_priority") or []
    if song.get("genre") in gp:
        score += (len(gp) - gp.index(song["genre"])) * 10
    st = spec.get("scene_targets") or {}
    sc = scene_count or {}
    if song.get("scene") in st:
        score += 8 + max(0, st[song["scene"]] - sc.get(song["scene"], 0)) * 2
    if spec.get("first_genre") and song.get("genre") == spec["first_genre"]:
        score += 3
    return score


def pick_playlist_songs(
    songs: list[dict[str, Any]],
    spec: dict[str, Any],
    *,
    used_titles: set[str],
) -> list[dict[str, Any]]:
    candidates = [s for s in songs if s["title"] not in used_titles]

    voice_target = dict(spec.get("voice_target") or {})
    voice_count = {k: 0 for k in voice_target}
    scene_count: dict[str, int] = {k: 0 for k in (spec.get("scene_targets") or {})}
    picked: list[dict[str, Any]] = []

    def voice_ok(s: dict[str, Any]) -> bool:
        v = s["vocal"]
        if v == "duet":
            for name, tgt in voice_target.items():
                if voice_count[name] < tgt:
                    return True
            return False
        if v not in voice_target:
            return True
        return voice_count[v] < voice_target[v]

    def assign_voice(s: dict[str, Any]) -> str:
        v = s["vocal"]
        if v == "duet":
            need = min(voice_target, key=lambda k: voice_count[k] / max(voice_target[k], 1))
            return need
        return v if v in voice_target else "James-SV"

    def add_song(s: dict[str, Any]) -> None:
        assigned = assign_voice(s)
        picked.append({**s, "assigned_vocal": assigned})
        if assigned in voice_count:
            voice_count[assigned] += 1
        scene = s.get("scene") or ""
        if scene in scene_count:
            scene_count[scene] += 1

    if spec.get("first_genre"):
        for s in sorted(candidates, key=lambda x: score_song(x, spec, scene_count), reverse=True):
            if s.get("genre") != spec["first_genre"]:
                continue
            if score_song(s, spec, scene_count) < 0:
                continue
            if not voice_ok(s):
                continue
            add_song(s)
            break

    # Pass 1: satisfy scene + genre
    while len(picked) < 20:
        ranked = sorted(candidates, key=lambda s: score_song(s, spec, scene_count), reverse=True)
        added = False
        for s in ranked:
            if s["title"] in {p["title"] for p in picked}:
                continue
            if not voice_ok(s):
                continue
            scene = s.get("scene") or ""
            st = spec.get("scene_targets") or {}
            if scene in st and scene_count.get(scene, 0) >= st[scene]:
                continue
            if score_song(s, spec, scene_count) < 0:
                continue
            add_song(s)
            added = True
            break
        if not added:
            break

    # Pass 2: fill to 20
    ranked = sorted(candidates, key=lambda s: score_song(s, spec, scene_count), reverse=True)
    for s in ranked:
        if len(picked) >= 20:
            break
        if s["title"] in {p["title"] for p in picked}:
            continue
        if not voice_ok(s):
            continue
        if score_song(s, spec, scene_count) < 0:
            continue
        add_song(s)

    # Pass 3: force fill if still short
    for s in ranked:
        if len(picked) >= 20:
            break
        if s["title"] in {p["title"] for p in picked}:
            continue
        if score_song(s, spec, scene_count) < 0:
            continue
        add_song(s)

    return picked[:20]


def order_by_emotion_curve(songs: list[dict[str, Any]], spec: dict[str, Any]) -> list[dict[str, Any]]:
    phases = spec.get("emotion_phases") or []
    sizes = spec.get("phase_sizes") or []
    if not phases or sum(sizes) != len(songs):
        return songs

    pools = {s["title"]: s for s in songs}
    remaining = list(songs)
    ordered: list[dict[str, Any]] = []

    if spec.get("first_genre"):
        for i, s in enumerate(remaining):
            if s.get("genre") == spec["first_genre"]:
                ordered.append(s)
                remaining.pop(i)
                break

    for (phase_name, emotions), size in zip(phases, sizes, strict=False):
        need = size - (1 if phase_name == phases[0][0] and spec.get("first_genre") and ordered else 0)
        if need <= 0:
            continue
        phase_pool = sorted(
            remaining,
            key=lambda s: (
                0 if s.get("emotion") in emotions else 1,
                -score_song(s, spec),
            ),
        )
        take = phase_pool[:need]
        for s in take:
            remaining.remove(s)
            ordered.append({**s, "phase": phase_name})
        if len(ordered) >= 20:
            break

    ordered.extend({**s, "phase": "fill"} for s in remaining)
    return ordered[:20]


def build_metadata_block(spec: dict[str, Any]) -> dict[str, str]:
    blocks = {
        "rainy_window_farewell": {
            "description": """雨打在窗上的时候，最容易想起一个人。

这是 StateVerge Music 的雨夜情歌歌单 —
20 首华语原创，James-SV 和 Fiona-SV 演唱，
配上纽约真实雨夜街景画面。

如果你正在经历离别、想念、或者只是一个安静的晚上 —
这份歌单是为你准备的。

🎧 适合：深夜独处 · 情绪低谷 · 雨天 · 失眠时
📍 视觉：NYC 真实雨夜街景，原创音乐 + 真实画面

更多歌单 →
StateVerge Music 国语 · 全部原创""",
            "tags": "国语情歌,华语情歌,雨夜歌单,想念一个人,失恋情歌,深夜情歌歌单,治愈系华语情歌,纽约雨夜,StateVergeMusic,原创音乐",
            "thumbnail_mood": "blue_night_rain",
        },
        "midnight_city_insomnia": {
            "description": """凌晨两点还醒着的时候，需要一些安静的歌。

不是情歌，不是流行 —
是适合一个人在城市的夜里慢慢听的华语原创音乐。

StateVerge Music 国语，
配上纽约深夜的天际线和街景。
当你睡不着、加班、或者只是想要一点陪伴时 —
这些歌会在这里。

🎧 适合：失眠 · 深夜工作 · 独处 · 城市生活
📍 视觉：NYC 深夜城市真实画面

更多歌单 →
StateVerge Music 国语 · 全部原创""",
            "tags": "失眠歌单,深夜歌单,城市夜晚,助眠音乐,华语轻音乐,一个人加班听的歌,纽约深夜,国语原创,StateVergeMusic",
            "thumbnail_mood": "cool_blue_skyline",
        },
        "ferry_farewell_journey": {
            "description": """有些再见，说出口的时候还没真正明白。
直到飞机起飞、渡轮离港、车开走的那一刻 —
才知道是什么时候和那个人、那座城、那段时光走散了。

这是 StateVerge Music 国语的远行歌单 —
20 首华语原创，关于离开、距离、想念。
配上纽约渡轮、机场、海港的真实画面。

献给所有在异乡的人，
献给所有送过别人远行的人。

🎧 适合：长途旅行 · 思乡 · 异乡夜晚 · 送别后的回程
📍 视觉：NYC 渡轮、海港、长公路真实画面

更多歌单 →
StateVerge Music 国语 · 全部原创""",
            "tags": "思乡歌单,远行歌曲,海外华人,异乡歌单,离别情歌,机场告别歌,国语原创,StateVergeMusic",
            "thumbnail_mood": "ferry_sunset",
        },
        "open_road_forward": {
            "description": """不是所有歌都需要悲伤。
有些歌，是关于走出去的。

这是 StateVerge Music 国语的远方歌单 —
20 首华语原创，关于公路、晨光、海岸、远方。
适合在你需要勇气、需要平静、
或者只是想去更远的地方的时候听。

配上纽约和海港的真实画面，
让你坐在车里、走在路上、看着窗外的时候 —
觉得自己不是一个人。

🎧 适合：驾驶 · 晨跑 · 远途旅行 · 给自己加油的时候
📍 视觉：NYC 公路、海港、晨曦真实画面

更多歌单 →
StateVerge Music 国语 · 全部原创""",
            "tags": "开车歌单,公路情歌,治愈歌单,励志华语,旅行歌单,自驾音乐,国语原创,StateVergeMusic",
            "thumbnail_mood": "sunrise_gold_road",
        },
    }
    return blocks.get(spec["id"], {})


def main() -> None:
    songs = load_registry()
    yt = load_youtube_index()
    used: set[str] = set()
    playlists: list[dict[str, Any]] = []

    for spec in PLAYLIST_SPECS:
        picked = pick_playlist_songs(songs, spec, used_titles=used)
        ordered = order_by_emotion_curve(picked, spec)
        for s in ordered:
            used.add(s["title"])
        meta = build_metadata_block(spec)
        tracks = []
        for i, s in enumerate(ordered, 1):
            vid = yt.get(s["title"], "")
            tracks.append(
                {
                    "position": i,
                    "title": s["title"],
                    "track_id": s["track_id"],
                    "genre": s["genre"],
                    "scene": s["scene"],
                    "scene_zh": s["scene_zh"],
                    "emotion": s["emotion"],
                    "vocal": s["assigned_vocal"],
                    "phase": s.get("phase", ""),
                    "youtube_video_id": vid,
                    "youtube_url": f"https://www.youtube.com/watch?v={vid}" if vid else "",
                    "mv_ready": bool(vid),
                }
            )
        voice_actual: dict[str, int] = {}
        for t in tracks:
            voice_actual[t["vocal"]] = voice_actual.get(t["vocal"], 0) + 1
        playlists.append(
            {
                "id": spec["id"],
                "slug": spec["slug"],
                "title_zh": spec["title_zh"],
                "youtube_title": spec["youtube_title"],
                "voice_target": spec["voice_target"],
                "voice_actual": voice_actual,
                "mv_ready_count": sum(1 for t in tracks if t["mv_ready"]),
                "description": meta.get("description", ""),
                "tags": meta.get("tags", ""),
                "thumbnail_mood": meta.get("thumbnail_mood", ""),
                "tracks": tracks,
            }
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    curated_path = OUT_DIR / "curated_playlists_v1.json"
    payload = {
        "version": "stateverge_music_zh_playlists_v1",
        "channel": "StateVerge Music 国语",
        "total_unique_songs": len(used),
        "publish_order_weeks": [
            {"week": 1, "playlist_id": "rainy_window_farewell", "title_zh": "雨夜窗边"},
            {"week": 2, "playlist_id": "midnight_city_insomnia", "title_zh": "午夜城市"},
            {"week": 3, "playlist_id": "ferry_farewell_journey", "title_zh": "渡轮告别"},
            {"week": 4, "playlist_id": "open_road_forward", "title_zh": "空旷公路"},
        ],
        "playlists": playlists,
    }
    curated_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    CONFIG_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Curated 4 playlists → {curated_path}")
    for pl in playlists:
        print(
            f"  {pl['title_zh']}: {len(pl['tracks'])} tracks, "
            f"MV ready {pl['mv_ready_count']}/20, voice {pl['voice_actual']}"
        )


if __name__ == "__main__":
    main()
