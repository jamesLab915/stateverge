"""Chinese emotion gold sentences for MV quote burn-in."""
from __future__ import annotations

import random
from typing import Any

from agents.music_v2_zh.genres import GENRES, GenreSpec

# Shared restrained pool — short, readable, resonant
_COMMON: list[str] = [
    "有些人离开了生活，却从未离开心里。",
    "真正放下，不是忘记，而是想起时不再疼痛。",
    "成年人的告别，往往没有最后一句再见。",
    "有些路，只能一个人慢慢走完。",
    "时间不会回答所有问题，但会让你学会沉默。",
    "我们终会在某个夜晚，与自己和解。",
    "温柔不是软弱，是看过风雨后的选择。",
    "有些想念，不必说出口，也会发光。",
    "夜深了，城市睡了，心事还醒着。",
    "你不必一直坚强，也可以只是累了。",
    "有些答案，不在追问里，在风里。",
    "生活没有如果，但还有明天。",
    "把遗憾放轻一点，把脚步放稳一点。",
    "有些故事没有结局，却教会我们成长。",
    "沉默有时，比千言万语更诚实。",
]

_GENRE_QUOTES: dict[str, list[str]] = {
    "healing": [
        "伤口会结痂，心也会慢慢愈合。",
        "允许自己慢下来，也是一种勇气。",
        "海风会带走一些沉重，留下一些平静。",
        "你值得被温柔对待，包括被自己。",
        "把今天放下，明天会轻一点。",
        "有些疲惫，睡一觉就会好一些。",
        "云会散开，光会回来。",
        "不必急着变好，先学会呼吸。",
    ],
    "inspirational": [
        "再往前走一步，天就亮一点。",
        "你走过的路，都会变成力量。",
        "失败不是终点，是下一次出发。",
        "坚持不一定立刻有回报，但一定有意义。",
        "把今天过好，就是对未来最好的投资。",
        "你比想象中更接近答案。",
        "风再大，也挡不住向前的脚步。",
        "希望从来不喧哗，只是悄悄站着。",
    ],
    "worship": [
        "黑夜再长，黎明总会到来。",
        "有些盼望，不必看见，也能相信。",
        "在安静里，心会听见更真实的声音。",
        "恩典常在，只是我们有时太忙。",
        "把忧虑交给夜晚，把平安留给清晨。",
        "星光很弱，却足够照亮一步路。",
        "海会起伏，但岸一直在。",
        "你并不孤单，光从未远离。",
    ],
    "sad_love": [
        "爱过的人，会在记忆里温柔地住着。",
        "有些感情结束了，感受却还在。",
        "雨落下的时候，想念也会落下。",
        "没说出口的，往往最难忘。",
        "我们学会了告别，却没学会不想念。",
        "灯还亮着，人却已经走了。",
        "有些距离，是心里量不出来的。",
        "爱过的痕迹，时间会轻轻收藏。",
    ],
    "breakup": [
        "好好告别，是对过去最后的温柔。",
        "放手不是不爱，是终于懂得尊重。",
        "各自安好，有时是最好的答案。",
        "有些门关上，是为了让风进来。",
        "不再追问，也是一种解脱。",
        "祝福不是假装，是真心希望你好。",
        "眼泪流完，心会腾出新的空间。",
        "分开之后，才学会好好爱自己。",
    ],
    "missing_you": [
        "想念是一条看不见的航线。",
        "海的那头，有我没说完的话。",
        "你在远方，我在夜里数着潮汐。",
        "有些距离，越量越漫长。",
        "窗口还亮着，像你还在。",
        "车流很长，心事更长。",
        "渡轮走了，思念还停在码头。",
        "远方的你，是否也看着同一片天。",
    ],
    "nostalgia": [
        "那些年的事，如今想起来会微笑。",
        "旧照片泛黄，感觉却还新鲜。",
        "时光是邮差，把回忆送到今天。",
        "有些夏天，一辈子只来一次。",
        "路口的风，还像当年那样吹。",
        "回不去的地方，住在心里就好。",
        "青春会走远，温度会留下。",
        "我们怀念的，也许是当时的自己。",
    ],
    "lonely_night": [
        "凌晨的城市，只有灯和心事醒着。",
        "独处不是孤独，是与自己对话。",
        "夜深了，允许自己什么都不想。",
        "影子很长，说明光还在。",
        "有些夜晚，适合把声音调低。",
        "城市睡了，你还醒着，也没关系。",
        "安静是一种奢侈，也是一种治愈。",
        "窗边的光，会陪你到天亮。",
    ],
    "piano_relax": [
        "让音符慢一点，心也会慢一点。",
        "呼吸之间，世界就安静了。",
        "不必填满每一秒，留白也是生活。",
        "钢琴落下，烦恼也会轻一点。",
        "把节奏放慢，把今天放过。",
        "柔软的时刻，值得被珍惜。",
        "听一首慢歌，像给自己拥抱。",
        "安静不是空，是心的归处。",
    ],
    "ambient_city": [
        "城市的灯，像无数未说完的故事。",
        "天际线很远，心却可以很近。",
        "霓虹闪烁，有人在等，有人在走。",
        "河岸的风，把夜晚吹得温柔。",
        "曼哈顿的夜，从不说谎。",
        "桥连接两岸，也连接想念。",
        "灯火万千，总有一盏为你留着。",
        "城市很大，心事也可以很小。",
    ],
}


def pick_quotes(
    genre_id: str,
    *,
    count: int = 15,
    rng: random.Random | None = None,
    seed: int | None = None,
) -> list[str]:
    """Return 10-20 unique short Chinese quotes for MV center burn."""
    r = rng or random.Random(seed)
    g = GENRES.get(genre_id) or GENRES["healing"]
    pool = list(_COMMON) + list(_GENRE_QUOTES.get(g.id, []))
    r.shuffle(pool)
    n = max(10, min(20, count))
    seen: set[str] = set()
    out: list[str] = []
    for q in pool:
        q = q.strip()
        if not q or q in seen:
            continue
        seen.add(q)
        out.append(q)
        if len(out) >= n:
            break
    return out


def quotes_to_timed_cues(
    quotes: list[str],
    duration_sec: float,
    *,
    min_gap: float = 20.0,
    max_gap: float = 30.0,
    hold: float = 5.0,
    skip_start: float = 12.0,
    skip_end: float = 8.0,
    rng: random.Random | None = None,
) -> list[dict[str, Any]]:
    """Schedule quotes every 20-30s during MV body."""
    r = rng or random.Random()
    cues: list[dict[str, Any]] = []
    t = skip_start
    qi = 0
    while t < duration_sec - skip_end and qi < len(quotes):
        cues.append({"text": quotes[qi], "start": round(t, 1), "end": round(min(t + hold, duration_sec - skip_end), 1)})
        qi += 1
        t += r.uniform(min_gap, max_gap)
    return cues
