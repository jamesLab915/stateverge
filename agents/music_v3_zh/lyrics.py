"""Lyrics + Suno prompt assembly."""
from __future__ import annotations

import random
from typing import Any

from agents.music_v3_zh.constants import (
    BANNED_TITLE_PATTERNS,
    DEFAULT_PROMPTS,
    EMOTION_TITLE_WORDS,
    PROMPT_LIBRARY,
    SCENE_ZH,
    STORY_ARCS,
    THUMBNAIL_POOL,
    TITLE_PREFIXES,
    TITLE_SUFFIXES,
)

_HOOKS = (
    "把夜色交给风",
    "在光里慢慢愈合",
    "向远方轻轻走去",
    "让心事停在这里",
    "等一场温柔的黎明",
    "把想念藏进海里",
    "在雨里学会沉默",
    "向明天伸出手",
    "把遗憾放得很轻",
    "在星光下安息",
    "让城市听见心跳",
    "把答案留给时间",
    "在风里找回自己",
    "把故事写进夜里",
    "向彼岸轻轻挥手",
    "后来才懂你的心",
    "如果还能遇见你",
    "晚风替我说晚安",
    "你也值得被爱啊",
    "别把自己弄丢了",
    "把脚步放得很慢",
    "让沉默替我说话",
    "把名字藏进潮汐",
    "在渡口学会转身",
    "把眼泪交给黎明",
    "让回忆慢慢褪色",
    "把明天握在手里",
    "在雪夜里等春天",
    "把温柔留给自己",
    "让海风带走遗憾",
)

_IMAGERY = (
    "路灯", "海风", "车窗", "渡口", "云层", "街角", "星河", "潮汐",
    "高架", "雨声", "信封", "旧照片", "末班车", "河面", "屋顶", "雪粒",
    "霓虹", "站台", "电话亭", "海岸线", "黎明", "影子", "咖啡杯", "航线",
    "钟声", "后视镜", "旧围巾", "月台", "灯塔", "梧桐", "玻璃", "余温",
    "空椅", "邮戳", "风铃", "台阶", "雾霭", "桥洞", "手札", "晚灯",
)

_VOCAL_PROMPT: dict[str, str] = {
    "male_warm": "warm male Mandarin vocal",
    "male_emotional": "male emotional Mandarin vocal",
    "female_soft": "gentle soft female Mandarin vocal",
    "female_breathy": "breathy intimate female Mandarin vocal",
    "duet": "male and female Mandarin duet",
}

_MUSIC_PROMPT: dict[str, str] = {
    "piano_ballad": "piano ballad arrangement",
    "acoustic_folk": "acoustic folk guitars",
    "worship_pop": "worship inspired pop production",
    "orchestral": "cinematic orchestral layers",
    "ambient": "ambient atmospheric pads",
    "cinematic": "cinematic pop production",
    "soft_rock": "soft rock band texture",
    "indie_pop": "indie pop warmth",
    "dream_pop": "dream pop haze",
    "lo_fi": "lo-fi intimate mix",
}

_VERSE_OPENERS = (
    "我把{img}握在手里",
    "{img}在{scene}低声说话",
    "路过{scene}时想起{img}",
    "{scene}的风吹过{img}",
    "我把心事交给{img}",
    "{img}映着{scene}的光",
    "在{scene}等{img}慢慢靠近",
    "{img}像你没说完的话",
)

_PRE_LINES = (
    "如果{img2}能听懂，{img1}就不必追问",
    "也许{img2}会改变，{img1}仍会留下",
    "当{img2}安静下来，{img1}还在路上",
    "我把{img2}放轻，{img1}却越来越真",
    "{img2}很远，{img1}却足够照亮一步",
)

_BRIDGE_LINES = (
    "当{scene}安静，{img3}还在心里",
    "我终于明白，{hook}",
    "{scene}教会我，{hook}",
    "原来{img3}一直都在，{hook}",
    "在{scene}尽头，我听见了{hook}",
)

_TAGS = ("微光", "轻响", "余温", "彼岸", "半梦", "浅眠", "远星", "晨雾", "晚潮", "清风")

_TITLE_BITS = tuple(
    f"{a}{b}" for a in ("风", "雨", "光", "夜", "海", "山", "城", "云", "星", "月", "影", "潮", "岸", "路", "梦", "声")
    for b in ("心", "情", "语", "痕", "迹", "念", "线", "点", "章", "页", "色", "调", "声", "音", "诗", "歌")
)

_MOMENTS = (
    "第一次学会", "忽然之间", "无声无息", "慢慢终于", "悄悄开始",
    "某个月末", "某个清晨", "某个黄昏", "某段旅途", "某次告别",
    "某场雨后", "某夜星辰", "某封信里", "某首歌后", "某次回头",
)

_OUTRO_LINES = (
    ("{img1}远了，{img2}还在", "{hook}"),
    ("{scene}睡了，{img1}还醒着", "{hook}"),
    ("把{img2}留在{scene}", "{hook}"),
    ("{img1}淡了，{img3}还亮", "{hook}"),
)


def _pick(seq: list[str] | tuple[str, ...], slot: int) -> str:
    return seq[slot % len(seq)]


def build_title(combo: dict[str, str], slot: int, *, used: set[str]) -> str:
    scene = combo["scene_zh"]
    emotion_word = EMOTION_TITLE_WORDS.get(combo["emotion"], "心事")
    scene_words = list(SCENE_ZH.values())
    emotion_words = list(EMOTION_TITLE_WORDS.values())

    candidates: list[str] = []
    for off in range(8000):
        prefix = _pick(TITLE_PREFIXES, slot + off)
        tag = _pick(_TAGS, slot + off * 5)
        core = _pick(THUMBNAIL_POOL, slot + off * 7)
        hook_bit = _pick(_HOOKS, slot + off * 11)[:4]
        bit = _pick(_TITLE_BITS, slot + off * 13)
        candidates.append(f"{prefix}{scene}{tag}")
        candidates.append(f"{scene}{tag}{emotion_word}")
        candidates.append(f"{tag}·{scene}")
        candidates.append(f"{core}·{scene}")
        candidates.append(f"{scene}·{hook_bit}")
        candidates.append(f"{scene}·{bit}")
        candidates.append(f"{core}·{bit}")
        candidates.append(f"写给{scene}的{emotion_word}")
        candidates.append(f"{_pick(scene_words, slot + off)}{_pick(emotion_words, slot + off * 3)}")
        for suffix in TITLE_SUFFIXES:
            if suffix:
                candidates.append(f"{core}{suffix}·{tag}")

    for title in candidates:
        title = title.strip()
        if not title or title in used:
            continue
        if any(b in title for b in BANNED_TITLE_PATTERNS):
            continue
        return title

    return f"未命名{slot % 100000}"


def build_thumbnail(title: str, slot: int) -> str:
    short = title
    for cut in ("之后", "里", "的路", "时", "写给", "路过"):
        short = short.replace(cut, "")
    if len(short) > 8:
        short = _pick(THUMBNAIL_POOL, slot)
    return short[:8]


def build_suno_prompt(combo: dict[str, str], title: str, slot: int) -> str:
    genre = combo["genre"]
    lib = PROMPT_LIBRARY.get(genre, DEFAULT_PROMPTS)
    base = lib[(slot + hash(title)) % len(lib)]
    vocal = _VOCAL_PROMPT.get(combo["vocal"], "Mandarin vocal")
    music = _MUSIC_PROMPT.get(combo["music_style"], "modern production")
    scene = SCENE_ZH.get(combo["scene"], combo["scene"])
    uid = f"sv3-{slot}-{combo['emotion']}-{combo['music_style']}-{combo['scene']}"
    story_hint = f"Mandarin {combo['genre']} song titled {title}"
    return (
        f"{story_hint}. {base}. {vocal}, {music}, theme: {title}, scene: {scene}, "
        f"emotion: {combo['emotion']}, story id {uid}, unique melody and lyrics only, "
        f"natural fluent Mandarin, strong chorus hook, professional radio quality, "
        f"no political content, no aggressive tone"
    )


def _lyrics_template_a(
    *,
    scene: str,
    story: str,
    hook: str,
    imgs: list[str],
    r: random.Random,
) -> list[str]:
    a, b, c, d = imgs[0], imgs[1], imgs[2], imgs[3]
    opener = _pick(_VERSE_OPENERS, r.randint(0, 999)).format(img=a, scene=scene)
    pre = _pick(_PRE_LINES, r.randint(0, 999)).format(img1=a, img2=d)
    bridge = _pick(_BRIDGE_LINES, r.randint(0, 999)).format(scene=scene, img3=c, hook=hook)
    out1, out2 = _pick(_OUTRO_LINES, r.randint(0, 999))
    return [
        "[Verse 1]",
        f"{story}，{opener}",
        f"我把{b}握在手里，等{c}慢慢靠近",
        "",
        "[Pre-Chorus]",
        pre,
        f"在{scene}里，我学会把心事放轻",
        "",
        "[Chorus]",
        f"{hook}，{b}为我亮着",
        f"{hook}，{c}还在路上",
        f"就让{d}作证，{a}不会走远",
        "",
        "[Verse 2]",
        f"我走过{scene}，把{b}留在身后",
        f"{a}很轻，{c}却很真",
        "",
        "[Pre-Chorus]",
        f"也许{d}会改变，{b}仍会留下",
        "",
        "[Chorus]",
        hook,
        f"{a}很深，{scene}很真",
        "",
        "[Bridge]",
        bridge,
        "",
        "[Final Chorus]",
        f"{hook}，{b}为我亮着",
        f"{hook}，明天还在路上",
        "",
        "[Outro]",
        out1.format(img1=a, img2=b, img3=c, scene=scene, hook=hook),
        out2.format(img1=a, img2=b, img3=c, scene=scene, hook=hook),
    ]


def _lyrics_template_b(
    *,
    scene: str,
    story: str,
    hook: str,
    imgs: list[str],
    r: random.Random,
) -> list[str]:
    a, b, c, d = imgs[0], imgs[1], imgs[2], imgs[3]
    return [
        "[Verse 1]",
        f"{story}",
        f"{a}落在{d}上，像没寄出的信",
        f"我在{scene}把{b}握得很轻",
        "",
        "[Pre-Chorus]",
        f"若{c}能回头，{a}就不必追问",
        f"我把{d}交给风，风交给夜",
        "",
        "[Chorus]",
        f"{hook}",
        f"{scene}很深，{b}很真",
        f"就让{c}替我，把想念说完",
        "",
        "[Verse 2]",
        f"后来路过{scene}，{d}还在等",
        f"{a}不说话，{c}却很亮",
        "",
        "[Pre-Chorus]",
        f"也许明天会下雨，{b}仍会留下",
        "",
        "[Chorus]",
        f"{hook}，{a}还在路上",
        f"{hook}，{scene}还在心里",
        "",
        "[Bridge]",
        f"当{scene}安静，我终于听见自己",
        f"原来{hook}，就是答案",
        "",
        "[Final Chorus]",
        f"{hook}，{b}为我亮着",
        f"{hook}，黎明慢慢靠近",
        "",
        "[Outro]",
        f"{d}远了，{a}还在",
        hook,
    ]


def _lyrics_template_c(
    *,
    scene: str,
    story: str,
    hook: str,
    imgs: list[str],
    r: random.Random,
) -> list[str]:
    a, b, c, d = imgs[0], imgs[1], imgs[2], imgs[3]
    return [
        "[Verse 1]",
        f"在{scene}，{story}",
        f"{c}映着{a}，{d}没有说话",
        "",
        "[Pre-Chorus]",
        f"我把{b}放进口袋，像藏起昨天",
        f"若{a}能听懂，就不必说再见",
        "",
        "[Chorus]",
        f"{hook}，别回头",
        f"{hook}，把{b}放轻",
        f"{c}作证，{scene}很真",
        "",
        "[Verse 2]",
        f"我学会在{scene}独自走路",
        f"{d}很轻，{a}却越来越亮",
        "",
        "[Pre-Chorus]",
        f"也许{b}会褪色，{c}仍会留下",
        "",
        "[Chorus]",
        f"{hook}",
        f"{a}很深，{d}还在",
        "",
        "[Bridge]",
        f"当{scene}起风，{hook}",
        f"我终于与自己和解",
        "",
        "[Final Chorus]",
        f"{hook}，{b}为我亮着",
        f"{hook}，明天还在路上",
        "",
        "[Outro]",
        f"{scene}远了，{a}还在",
        hook,
    ]


def _lyrics_template_d(
    *,
    scene: str,
    story: str,
    hook: str,
    imgs: list[str],
    r: random.Random,
    title: str,
) -> list[str]:
    a, b, c, d = imgs[0], imgs[1], imgs[2], imgs[3]
    return [
        "[Verse 1]",
        f"{story}，名叫《{title}》",
        f"{b}和{c}在{scene}擦肩",
        f"{a}记住了{d}的轮廓",
        "",
        "[Pre-Chorus]",
        f"我不说遗憾，只说{scene}真",
        f"把{title[:2] or '心事'}交给风",
        "",
        "[Chorus]",
        f"{hook}，像{a}落在{d}",
        f"{hook}，{b}还在等",
        f"{scene}作证，{c}没有走远",
        "",
        "[Verse 2]",
        f"我把{title}唱给{a}听",
        f"{d}很轻，{scene}却很深",
        "",
        "[Pre-Chorus]",
        f"若{c}会沉默，{b}仍会回答",
        "",
        "[Chorus]",
        hook,
        f"{a}与{scene}都很真",
        "",
        "[Bridge]",
        f"我终于在{scene}听懂自己",
        f"{hook}，就是结局",
        "",
        "[Final Chorus]",
        f"{hook}，{b}为我亮着",
        f"{hook}，明天还在路上",
        "",
        "[Outro]",
        f"{d}远了，{title}还在",
        hook,
    ]


_TEMPLATES = (
    _lyrics_template_a,
    _lyrics_template_b,
    _lyrics_template_c,
    _lyrics_template_d,
)


def build_lyrics(combo: dict[str, str], title: str, slot: int) -> str:
    r = random.Random(slot ^ hash(title) ^ hash(combo["scene"]) ^ hash(combo["genre"]))
    scene = SCENE_ZH.get(combo["scene"], combo["scene"])
    arcs = STORY_ARCS.get(combo["genre"], STORY_ARCS["default"])
    story = arcs[(slot + len(title)) % len(arcs)].format(scene=scene)
    hook = _pick(_HOOKS, slot + r.randint(0, len(_HOOKS) - 1))
    imgs = list(_IMAGERY)
    r.shuffle(imgs)
    template = _TEMPLATES[(slot + r.randint(0, 99)) % len(_TEMPLATES)]
    if template is _lyrics_template_d:
        lines = template(scene=scene, story=story, hook=hook, imgs=imgs, r=r, title=title)
    else:
        lines = template(scene=scene, story=story, hook=hook, imgs=imgs, r=r)
    moment = _pick(_MOMENTS, slot + r.randint(0, 99))
    tag = _pick(_TAGS, slot + r.randint(0, 99))
    lines.insert(1, f"{moment}{scene}，{tag}把故事写进歌里")
    lines.insert(0, f"《{title}》")
    return "\n".join(lines)


def build_description(title: str, combo: dict[str, str], artist: str) -> str:
    scene = SCENE_ZH.get(combo["scene"], combo["scene"])
    intro = f"在{scene}里，听见一首关于{combo['emotion']}的歌。"
    summary = f"《{title}》以{combo['genre']}为底色，讲述一段克制而真实的故事。"
    return (
        f"{intro}\n\n{summary}\n\n"
        f"演唱：{artist}\n"
        f"场景：{scene}\n"
        f"情绪：{combo['emotion']}\n\n"
        f"StateVerge Music V3 — 温柔 · 真实 · 克制\n\n"
        f"感谢聆听。订阅 StateVerge Music，获取更多治愈与陪伴音乐。"
    )


def build_hashtags(combo: dict[str, str], title: str) -> list[str]:
    tags = ["StateVerge", "StateVergeMusic", "华语音乐", "中文MV", combo["genre"], combo["emotion"], combo["scene"]]
    return list(dict.fromkeys(tags))[:12]
