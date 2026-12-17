"""StateVerge Music V2 — genre definitions and visual matching."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

GENRE_IDS = (
    "healing",
    "inspirational",
    "worship",
    "sad_love",
    "breakup",
    "missing_you",
    "nostalgia",
    "lonely_night",
    "piano_relax",
    "ambient_city",
)


@dataclass(frozen=True)
class GenreSpec:
    id: str
    label_zh: str
    emotions: tuple[str, ...]
    visual_tags: tuple[str, ...]
    visual_style_zh: str
    suno_mood: str
    suno_instruments: str
    bpm_range: tuple[int, int]
    title_themes: tuple[str, ...]
    lyric_imagery: tuple[str, ...]


GENRES: dict[str, GenreSpec] = {
    "healing": GenreSpec(
        id="healing",
        label_zh="治愈",
        emotions=("healing", "peaceful", "grateful", "reflective"),
        visual_tags=("海边", "日落", "公园", "云海", "coast", "sunset", "park", "cloud"),
        visual_style_zh="海边日落 · 公园漫步 · 云海远眺",
        suno_mood="gentle healing Mandarin ballad, warm and soothing",
        suno_instruments="soft piano, acoustic guitar, light strings, ambient pads",
        bpm_range=(62, 76),
        title_themes=("海风", "慢下来的夜晚", "云上的光", "把心事交给风", "安静的归途"),
        lyric_imagery=("海浪", "晚风", "树影", "云层", "呼吸", "愈合"),
    ),
    "inspirational": GenreSpec(
        id="inspirational",
        label_zh="励志",
        emotions=("uplifting", "hopeful", "reflective", "grateful"),
        visual_tags=("日出", "公路", "天际线", "晨光", "sunrise", "highway", "horizon", "dawn"),
        visual_style_zh="日出公路 · 城市天际线 · 向前走的清晨",
        suno_mood="uplifting Mandarin pop ballad, sincere and restrained",
        suno_instruments="piano, acoustic guitar, light drums, warm strings",
        bpm_range=(72, 88),
        title_themes=("再往前走", "天亮之前", "没有白走的路", "把光握在手里", "向上的清晨"),
        lyric_imagery=("脚步", "晨光", "远方", "坚持", "风", "答案"),
    ),
    "worship": GenreSpec(
        id="worship",
        label_zh="信仰希望",
        emotions=("hopeful", "peaceful", "grateful", "uplifting"),
        visual_tags=("日出", "海浪", "星空", "山脉", "sunrise", "ocean", "stars", "mountain"),
        visual_style_zh="日出海浪 · 星空山脉 · 安静盼望",
        suno_mood="reverent Mandarin worship ballad, hopeful not preachy",
        suno_instruments="piano, soft choir pad, acoustic guitar, ambient texture",
        bpm_range=(60, 74),
        title_themes=("仍有盼望", "静默中的光", "海上的恩典", "星空下的祷告", "山那边的平安"),
        lyric_imagery=("星光", "海浪", "恩典", "盼望", "清晨", "安息"),
    ),
    "sad_love": GenreSpec(
        id="sad_love",
        label_zh="伤感爱情",
        emotions=("heartbroken", "nostalgic", "lonely", "reflective"),
        visual_tags=("雨天", "夜景", "城市灯光", "空旷街道", "rain", "night", "city", "street", "neon"),
        visual_style_zh="雨夜城市 · 霓虹空街 · 车窗倒影",
        suno_mood="melancholic Mandarin love ballad, cinematic and restrained",
        suno_instruments="piano, cello, soft synth pad, minimal percussion",
        bpm_range=(58, 70),
        title_themes=("雨停之后", "没说完的话", "空出来的位置", "灯还亮着", "最后一场雨"),
        lyric_imagery=("雨", "路灯", "车窗", "沉默", "回忆", "距离"),
    ),
    "breakup": GenreSpec(
        id="breakup",
        label_zh="分手",
        emotions=("heartbroken", "reflective", "lonely", "nostalgic"),
        visual_tags=("雨天", "夜景", "空旷", "车窗", "rain", "night", "empty", "window"),
        visual_style_zh="雨夜分手 · 空荡房间 · 未删的照片",
        suno_mood="bittersweet Mandarin breakup ballad, mature and quiet",
        suno_instruments="piano, acoustic guitar, distant strings",
        bpm_range=(56, 68),
        title_themes=("好好告别", "各自安好", "删不掉的语气", "不再追问", "放你走远"),
        lyric_imagery=("告别", "门", "雨", "沉默", "祝福", "转身"),
    ),
    "missing_you": GenreSpec(
        id="missing_you",
        label_zh="思念",
        emotions=("nostalgic", "lonely", "romantic", "reflective"),
        visual_tags=("渡轮", "海面", "天际线", "夜晚车流", "ferry", "ocean", "horizon", "traffic"),
        visual_style_zh="渡轮海面 · 远方天际 · 夜晚车流",
        suno_mood="longing Mandarin ballad, ocean and city night imagery",
        suno_instruments="piano, soft strings, ambient pads, light guitar",
        bpm_range=(60, 72),
        title_themes=("渡轮那头", "海对面的你", "深夜还亮着", "远方的窗口", "想你的航线"),
        lyric_imagery=("渡轮", "海面", "航线", "窗口", "距离", "潮汐"),
    ),
    "nostalgia": GenreSpec(
        id="nostalgia",
        label_zh="回忆",
        emotions=("nostalgic", "reflective", "peaceful", "grateful"),
        visual_tags=("黄昏", "老街", "车窗", "旧照片", "dusk", "alley", "memory", "golden_hour"),
        visual_style_zh="黄昏老街 · 旧日车窗 · 金色回忆",
        suno_mood="nostalgic Mandarin pop, warm film-like atmosphere",
        suno_instruments="acoustic guitar, piano, warm pads, light strings",
        bpm_range=(64, 78),
        title_themes=("那年夏天", "旧站台", "泛黄的路口", "回不去的晴朗", "时光邮差"),
        lyric_imagery=("旧照片", "站台", "夏天", "路口", "风", "时光"),
    ),
    "lonely_night": GenreSpec(
        id="lonely_night",
        label_zh="深夜独处",
        emotions=("lonely", "reflective", "peaceful", "nostalgic"),
        visual_tags=("深夜", "路灯", "空街", "窗户", "midnight", "streetlight", "window", "quiet"),
        visual_style_zh="深夜路灯 · 空荡街道 · 窗边独处",
        suno_mood="late-night Mandarin ballad, intimate and quiet",
        suno_instruments="piano, soft synth, minimal beats, ambient texture",
        bpm_range=(58, 68),
        title_themes=("凌晨两点", "还没睡的人", "灯下的影子", "城市睡着了", "只剩自己"),
        lyric_imagery=("凌晨", "影子", "窗户", "安静", "城市", "独处"),
    ),
    "piano_relax": GenreSpec(
        id="piano_relax",
        label_zh="钢琴放松",
        emotions=("peaceful", "healing", "reflective", "grateful"),
        visual_tags=("钢琴", "窗边", "晨光", "云海", "piano", "window", "morning", "cloud"),
        visual_style_zh="窗边钢琴 · 晨光云海 · 慢呼吸",
        suno_mood="calm Mandarin piano vocal, breathable and minimal",
        suno_instruments="solo piano, soft vocal, light ambient pad",
        bpm_range=(54, 66),
        title_themes=("慢一点的呼吸", "窗边的光", "安静片刻", "云上小憩", "把今天放下"),
        lyric_imagery=("呼吸", "窗边", "晨光", "安静", "片刻", "慢"),
    ),
    "ambient_city": GenreSpec(
        id="ambient_city",
        label_zh="城市氛围",
        emotions=("reflective", "peaceful", "nostalgic", "hopeful"),
        visual_tags=(
            "NYC",
            "Hoboken",
            "Manhattan",
            "Brooklyn Bridge",
            "skyline",
            "Hudson",
            "harbor",
        ),
        visual_style_zh="NYC · Hoboken · Manhattan Skyline · Brooklyn Bridge",
        suno_mood="cinematic Mandarin city ambient vocal, NYC night skyline",
        suno_instruments="piano, ambient pads, soft guitar, cinematic strings",
        bpm_range=(66, 80),
        title_themes=("曼哈顿的夜", "哈德逊河边", "布鲁克林的风", "城市会记得", "霓虹与星光"),
        lyric_imagery=("天际线", "河岸", "霓虹", "地铁", "风", "灯火"),
    ),
}

EMOTION_TAGS = (
    "hopeful",
    "nostalgic",
    "lonely",
    "peaceful",
    "grateful",
    "heartbroken",
    "reflective",
    "uplifting",
    "romantic",
    "healing",
)


def get_genre(genre_id: str) -> GenreSpec:
    gid = (genre_id or "healing").strip().lower()
    if gid not in GENRES:
        raise ValueError(f"unknown genre: {genre_id}. choices: {', '.join(GENRES)}")
    return GENRES[gid]


def genre_as_dict(genre_id: str) -> dict[str, Any]:
    g = get_genre(genre_id)
    return {
        "id": g.id,
        "label_zh": g.label_zh,
        "emotions": list(g.emotions),
        "visual_tags": list(g.visual_tags),
        "visual_style_zh": g.visual_style_zh,
    }
