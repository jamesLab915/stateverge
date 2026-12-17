"""按运营方案的标题/描述/标签模板生成 YouTube 发布元数据。"""
import re

from config import CHANNEL_NAME, INTRO_SECONDS
from video_compose import SECTION_ORDER, calc_durations

_CHAPTER_LABELS = {
    "开场钩子": "开场",
    "作品背景": "作品背景",
    "细节解读": "细节解读",
    "历史影响": "历史影响",
    "金句收尾": "总结",
}

FIXED_TAGS = ["名作背后", "艺术解说", "世界名画", "博物馆", "艺术史"]


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？])", (text or "").replace("\n", ""))
    return [p.strip() for p in parts if len(p.strip()) >= 6]


def _hms(t: float) -> str:
    t = int(round(t))
    h, t = divmod(t, 3600)
    m, s = divmod(t, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def build_title(artwork_cn: str, artist: str, sections: dict) -> str:
    hook = _sentences(sections.get("开场钩子", ""))
    angle = ""
    # 优先取钩子里的疑问句作为“意外角度”
    for s in hook:
        if "？" in s or "?" in s:
            angle = s.rstrip("？?")
            break
    if not angle and hook:
        angle = hook[0].rstrip("。")
    angle = angle[:24] if angle else f"{artist}藏起来的秘密"
    title = f"《{artwork_cn}》：{angle} | {CHANNEL_NAME}"
    return title[:100]


def build_chapters(sections: dict, audio_duration: float) -> list[tuple[str, str]]:
    durs = calc_durations(sections, audio_duration)
    chapters: list[tuple[str, str]] = []
    t = INTRO_SECONDS
    for i, sec in enumerate(SECTION_ORDER):
        label = _CHAPTER_LABELS.get(sec, sec)
        start = 0.0 if i == 0 else t  # 首章必须 0:00
        chapters.append((_hms(start), label))
        t += durs[i]
    return chapters


def build_tags(artwork_cn: str, artist: str, museum: str) -> list[str]:
    extra = [artwork_cn, artist, museum, "世界名作", "名画解读", "art history"]
    out: list[str] = []
    for t in FIXED_TAGS + extra:
        t = (t or "").strip()
        if t and t.lower() not in {x.lower() for x in out}:
            out.append(t)
    return out[:15]


def build_description(artwork_cn, artist, year, museum, sections, audio_duration) -> str:
    hook = "".join(_sentences(sections.get("开场钩子", ""))[:3])[:120]
    details = _sentences(sections.get("细节解读", ""))[:3]
    highlights = "\n".join(f"• {d.rstrip('。')}" for d in details) or "• 三个你没注意到的细节"
    chapters = "\n".join(f"{ts} {label}" for ts, label in build_chapters(sections, audio_duration))

    def _hashtag(t: str) -> str:
        return "#" + re.sub(r"\s+", "", t.strip())

    tags_line = " ".join(_hashtag(t) for t in [CHANNEL_NAME, "艺术解说", artwork_cn, artist, "世界名画"])
    return (
        f"{artwork_cn}，{artist}，{year}，现藏于{museum}。\n\n"
        f"{hook}\n\n"
        f"本集看点：\n{highlights}\n\n"
        f"章节时间戳：\n{chapters}\n\n"
        f"{tags_line}"
    )[:5000]


def build_metadata(artwork_cn, artist, year, museum, script, audio_duration) -> dict:
    sections = script.get("sections", {})
    return {
        "artwork_cn": artwork_cn,
        "artist": artist,
        "year": year,
        "museum": museum,
        "youtube_title": build_title(artwork_cn, artist, sections),
        "youtube_description": build_description(artwork_cn, artist, year, museum, sections, audio_duration),
        "youtube_tags": build_tags(artwork_cn, artist, museum),
        "category_id": "27",
        "char_count": script.get("char_count"),
        "estimated_minutes": script.get("estimated_minutes"),
    }
