#!/usr/bin/env python3
"""Build 张子维 Album 01 — 12 anchor tracks for Suno batch submission."""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).parent / "zhang_ziwei_album_01.json"
DOCS = (
    Path(__file__).resolve().parents[2]
    / "docs/stateverge_music/zhang_ziwei/album_01_sanchongdaiji"
)

BASE_STYLE = (
    "StateVerge Music, original fictional Mandarin artist, "
    "2000s Chinese city folk pop, professional production, Mandarin lyrics"
)

PROMPT_TAIL = (
    "Ziwei Zhang brand male vocal, warm baritone, storytelling verse, "
    "restrained emotional chorus, no vocal showoff, cinematic, "
    "original fictional artist, unique melody and lyrics for this song only, "
    "distinct chorus hook, do not reuse hooks from other tracks"
)

# (title, bpm, arrangement clause, style_suffix, lyrics)
TRACKS: list[tuple[str, int, str, str, str]] = [
    (
        "望北高架",
        74,
        "piano and acoustic guitar, light strings on chorus, real drum kit chorus, highway night",
        "2000s city folk pop, commute",
        """[Intro]

[Verse 1]
四点二十 望北高架
车灯连成 看不见尽头的线
我还不习惯 江州的冷
把澄湾 留在后视镜里面

[Verse 2]
第一次独自 穿过这座城
收音机里 放着陌生的歌
口袋剩几张 换过的纸币
却换不来 一张安稳的床

[Pre-Chorus]
但风从北边来
推着我 继续往前

[Chorus]
望北高架 还亮着
像有人 没睡着的窗
我不回头 也不喊
把明天 交给这一程的光

[Bridge]
行李很轻 心却很重
重到 只能唱给夜风听

[Chorus]
望北高架 还亮着
像有人 没睡着的窗
我不回头 也不喊
把明天 交给这一程的光

[Outro]
高架上的风 还在吹""",
    ),
    (
        "七号码头",
        75,
        "piano and acoustic, string section on chorus, distant ferry horn outro",
        "2000s ferry harbor folk",
        """[Intro]

[Verse 1]
七号码头 汽笛三声
人群里 我找不到熟悉的名字
江面反光 晃花了眼睛
像刚来时 那些说不清的日子

[Verse 2]
有人离开 有人刚靠岸
我站在中间 不知道该往哪边
手里捏着 一张过期的票
却还在等 一个不会来的点

[Pre-Chorus]
直到听见 远处的钟
原来 每一班 都要开走

[Chorus]
七号码头 风很大
吹不散 心里那一点怕
我还是来 还是等
等城市 给我一处可以落下的灯

[Bridge]
渡轮远去 水纹散开
像日子 慢慢有了形状

[Chorus]
七号码头 风很大
吹不散 心里那一点怕
我还是来 还是等
等城市 给我一处可以落下的灯

[Outro]
汽笛一声 又一声""",
    ),
    (
        "凌晨末班车",
        70,
        "solo piano intro, fingerpicked guitar, soft brush drums, full band chorus",
        "2000s intimate folk ballad, last train",
        """[Intro]

[Verse 1]
站台空着 只剩我
末班地铁 在轨道尽头停
玻璃上映出 一张疲惫的脸
是这一年 写给自己的信

[Verse 2]
换乘通道 风从背后吹
像故乡 轻轻推了我一把
我数过多少 这样的凌晨
从不懂 到慢慢学会不说话

[Pre-Chorus]
但车厢门开 灯还亮
像说 还能再撑一站

[Chorus]
凌晨末班车 别错过
把白天 丢在身后那站
我还在这儿 还没走
把硬撑 唱成一点点温柔

[Bridge]
座位空着 像留给我
把没说完的话 交给轨道

[Chorus]
凌晨末班车 别错过
把白天 丢在身后那站
我还在这儿 还没走
把硬撑 唱成一点点温柔

[Outro]
轨道尽头 还有光""",
    ),
    (
        "往江州去的人",
        78,
        "bright acoustic verse, strings verse 2, hopeful chorus",
        "2000s newcomer city folk",
        """[Intro]

[Verse 1]
旧车站 雨刚停
我拖着行李 踏上往江州的路
站牌上 写着我不认识的字
像未来 还没学会怎么读

[Verse 2]
长途车 晃了一整夜
梦里全是 海和旧码头
醒来时 窗外已是高楼
我成了 往江州去的人

[Pre-Chorus]
车进隧道 光一闪
像说 别害怕 往前

[Chorus]
往江州去的人 还在走
把小小的城 放进行李里头
我不确定 哪一站是我
但脚步 已经不会退后

[Bridge]
第一次看见 这么多灯
原来 迷路 也可以很亮

[Chorus]
往江州去的人 还在走
把小小的城 放进行李里头
我不确定 哪一站是我
但脚步 已经不会退后

[Outro]
江州 我来了""",
    ),
    (
        "后来风停了",
        74,
        "acoustic and piano, wave and wind texture, layered male chorus, Hudson river mood",
        "2000s reflective folk, riverside",
        """[Intro]

[Verse 1]
Hudson 堤岸 风停了
河面剩下 一条安静的金线
我把名字 写进沙里
又被潮 轻轻抹平不见

[Verse 2]
那些说过的话 散在黄昏
像码头 不再回头的船
我没有追 也没有问
只是站久 让心里落地一点

[Pre-Chorus]
原来 失去 也可以
不再 和命运争辩

[Chorus]
后来风停了 我还在这儿
不是等谁 是学会和自己相见
河对岸 灯慢慢亮
像日子 终于愿意变简单

[Bridge]
风停的时候 才听见
心里 还有一句没唱完

[Chorus]
后来风停了 我还在这儿
不是等谁 是学会和自己相见
河对岸 灯慢慢亮
像日子 终于愿意变简单

[Outro]
风又起 我不躲""",
    ),
    (
        "路灯亮着",
        77,
        "piano led, soft strings, tender chorus, warm window light",
        "2000s urban ballad, street lamp",
        """[Intro]

[Verse 1]
你走以后 路口那盏路灯
还是每天 准时在黄昏亮
我路过时 会慢半拍
像怕踩碎 落在地上的光

[Verse 2]
旧信箱 没有再塞信
我却还是 习惯绕这条路
不是等 一个答案回来
是谢谢 它曾把我送回家

[Pre-Chorus]
有些温暖 不必说
亮着 就够了

[Chorus]
路灯亮着 像没改过
照我 把影子走完整
我不回头 也不怨
把过去 放在光里 轻轻关

[Bridge]
你留下的 不是遗憾
是这条 我认得回家的路

[Chorus]
路灯亮着 像没改过
照我 把影子走完整
我不回头 也不怨
把过去 放在光里 轻轻关

[Outro]
灯还亮着 夜还长""",
    ),
    (
        "如果你还记得",
        76,
        "acoustic guitar, cello pad, Manhattan dusk, cinematic strings on chorus",
        "2000s nostalgic city folk, sunset",
        """[Intro]

[Verse 1]
曼哈顿 黄昏 把楼染成铜色
我站在桥边 看河面慢慢暗
如果你还记得 那个冬天
我们曾在 同一班地铁里交换沉默

[Verse 2]
后来各走 各的换乘口
没留电话 也没说理由
不是恨 只是年轻 不懂留
把当时 当作还会再遇的头

[Pre-Chorus]
如今 我只剩 一张旧票根
折痕里 还有你的温度

[Chorus]
如果你还记得 别回答
让回忆 停在最刚好的时候
我路过 不打扰
把名字 还给 那个黄昏的口

[Bridge]
记得 就够了
不必 再把故事 说破

[Chorus]
如果你还记得 别回答
让回忆 停在最刚好的时候
我路过 不打扰
把名字 还给 那个黄昏的口

[Outro]
黄昏 落进河里""",
    ),
    (
        "海边来信",
        76,
        "nylon guitar and piano, ocean wave texture outro, Hoboken river gold line",
        "2000s coastal letter folk",
        """[Intro]

[Verse 1]
Hoboken 的下午 有封没署名的信
信封上是 咸咸的海风
我拆开 只有一行字
说 别急着 把根拔得太深

[Verse 2]
我不知道 是谁写来的
像澄湾 隔着千里 喊我名字
江州太吵 信太轻
轻到 要在安静里才听得见

[Pre-Chorus]
原来 有些指引
不用 把路说满

[Chorus]
海边来信 我收好了
不回答 也不追问
把浪声 放进衣兜
在城里 慢慢走 慢慢认

[Bridge]
信纸折痕 像旧码头
提醒我 从哪来 要往哪去

[Chorus]
海边来信 我收好了
不回答 也不追问
把浪声 放进衣兜
在城里 慢慢走 慢慢认

[Outro]
河面 一条金线""",
    ),
    (
        "天快亮了",
        76,
        "piano led, strings swell on chorus, dawn hope, city ambience fade out",
        "2000s inspirational folk ballad, dawn",
        """[Intro]

[Verse 1]
熬最深的夜 窗还黑着
我听见 城市深处 有早班启动
不是 已经亮了
是天 快亮了 那一点点蓝

[Verse 2]
跑过太多 没终点的高架
摔过 也还学会 把歌写完
不再证明 给谁看
只想 把路 走成 自己的岸

[Pre-Chorus]
风从东边来
像有人 轻轻说 继续

[Chorus]
天快亮了 别回头
把黑夜 交给 刚退的潮
我还在这儿 还没走
把硬过的路 唱成 一点点好

[Bridge]
不是 已经赢了
是终于 愿意 相信 下一程

[Chorus]
天快亮了 别回头
把黑夜 交给 刚退的潮
我还在这儿 还没走
把硬过的路 唱成 一点点好

[Outro]
第一道光 落在窗上""",
    ),
    (
        "归途有光",
        82,
        "acoustic strum verse, marching snare pre-chorus, anthemic chorus, road trip",
        "2000s homeward folk rock",
        """[Intro]

[Verse 1]
公路延伸 像没尽头
后视镜里 江州 慢慢变小
不是逃 是终于
可以把 心 带回 该在的地方

[Verse 2]
油箱还有 半格油
够我 穿过 这一段 长隧道
出口的光 不是偶然
像等很久 才打开的门

[Pre-Chorus]
每一里 都算数
哪怕 没人 为我鼓掌

[Chorus]
归途有光 在前方
不用跑 慢慢开 也能到
我把歌 放在副驾上
让风 帮我把 疲惫 慢慢放

[Bridge]
路还长 但不再怕
怕的是 从未 真正出发

[Chorus]
归途有光 在前方
不用跑 慢慢开 也能到
我把歌 放在副驾上
让风 帮我把 疲惫 慢慢放

[Outro]
海平线 出现了""",
    ),
    (
        "平安经过这里",
        79,
        "piano and acoustic build, choir harmonies on chorus, open sky Hawaii mood",
        "2000s faith-tinged folk, gratitude without religion",
        """[Intro]

[Verse 1]
风暴过后 天很干净
像有人 把云 都擦了一遍
我站在 开阔的海边
第一次 觉得 小也有小的宽

[Verse 2]
不必 解释 走过的路
不必 证明 受过的难
只要 还能 把呼吸 放平稳
就已经 是很大的答案

[Pre-Chorus]
像光 找到我
不是 我 去抓光

[Chorus]
平安经过这里 就够了
把名字 留给 这一阵浪
我不求 更多回响
只求 心里 还亮着 那一盏

[Bridge]
谢过 这一程
把温暖 交给 下一个 赶夜的人

[Chorus]
平安经过这里 就够了
把名字 留给 这一阵浪
我不求 更多回响
只求 心里 还亮着 那一盏

[Outro]
浪退 天远 人轻""",
    ),
    (
        "风暴之后",
        80,
        "piano ballad build, orchestral strings, light rock drums final chorus, seaside after rain",
        "2000s uplifting folk, after storm",
        """[Intro]

[Verse 1]
雨停以后 街口还湿着
霓虹倒在水里 像第二条路
我撑伞 走过 熟悉的方向
发现 没倒的 比想象的多

[Verse 2]
那些以为 过不去的关
后来 都成了 歌里的段
不是 变强 是学会
在风里 还保留 一点暖

[Pre-Chorus]
风暴之后 不必喊
安静 也能 很满

[Chorus]
风暴之后 我还站着
把灰 走成 可以走的路
像有人 把灯 留在路口
等我 把 明天 接得住

[Bridge]
不必 问 为什么
只要 还 愿意 继续唱

[Chorus]
风暴之后 我还站着
把灰 走成 可以走的路
像有人 把灯 留在路口
等我 把 明天 接得住

[Outro]
海浪 一下 又一下""",
    ),
]

BANNED = (
    "宝贝", "亲爱的", "老公", "老婆", "爱到天荒地老", "为你疯狂",
    "撕心裂肺", "全世界只剩下你", "非你不可", "绝绝子", "yyds",
)


def validate_lyrics(text: str, title: str) -> None:
    for word in BANNED:
        if word in text:
            raise ValueError(f"{title}: banned word {word!r}")


def build_prompt(bpm: int, arrangement: str) -> str:
    return f"{PROMPT_TAIL}, {arrangement}, {bpm} BPM"


def build_style(suffix: str) -> str:
    return f"{BASE_STYLE}, Ziwei Zhang, {suffix}"


def main() -> None:
    variants = []
    for i, (title, bpm, arrangement, style_suffix, lyrics) in enumerate(TRACKS, 1):
        validate_lyrics(lyrics, title)
        variants.append(
            {
                "title": f"三时代纪 — {title}",
                "track_number": i,
                "song_title": title,
                "prompt": build_prompt(bpm, arrangement),
                "style": build_style(style_suffix),
                "lyrics": lyrics,
                "bpm": bpm,
            }
        )

    album = [
        {
            "category": "zhang_ziwei_album_01_sanchongdaiji",
            "style": build_style("2000s Mandarin city folk anthology"),
            "prompt": variants[0]["prompt"],
            "title": "三时代纪",
            "artist": "张子维 Ziwei Zhang",
            "album_note": "Album 01 — 12 anchor tracks, three eras 2001-2015",
            "no_vocals": False,
            "n_songs": 1,
            "wait_sec": 900,
            "target": 12,
            "submissions_per_round": 2,
            "submit_gap": 10,
            "batch_delay": 120,
            "prompt_variants": variants,
        }
    ]

    OUT.write_text(json.dumps(album, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(variants)} tracks → {OUT}")

    DOCS.mkdir(parents=True, exist_ok=True)
    for v in variants:
        path = DOCS / f"{v['track_number']:02d}_{v['song_title']}.md"
        path.write_text(
            f"# {v['song_title']}\n\n"
            f"> 张子维 · 专辑《三时代纪》· Track {v['track_number']}/12\n\n"
            f"**BPM:** {v['bpm']}  \n"
            f"**Style:** {v['style']}\n\n"
            f"## Suno Lyrics\n\n```\n{v['lyrics']}\n```\n",
            encoding="utf-8",
        )
    readme = DOCS / "README.md"
    readme.write_text(
        "# 张子维 · 专辑《三时代纪》\n\n"
        "StateVerge Music · Album 01 · 12 首三时代锚点曲\n\n"
        "| # | 歌名 | 时代 |\n"
        "|---|------|------|\n"
        + "\n".join(
            f"| {v['track_number']} | {v['song_title']} | "
            f"{'第一' if v['track_number'] <= 4 else '第二' if v['track_number'] <= 8 else '第三'}时代 |"
            for v in variants
        )
        + "\n\n"
        "生成 Suno：`scripts/suno/generate_zhang_ziwei_album_01.sh`\n",
        encoding="utf-8",
    )
    print(f"Wrote lyrics docs → {DOCS}")


if __name__ == "__main__":
    main()
