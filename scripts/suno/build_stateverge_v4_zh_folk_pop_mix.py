#!/usr/bin/env python3
"""Build StateVerge Music V4 ZH — folk/pop x heartbreak/healing mix batch.

Batch 1 of ~8-9 needed to reach a 100-song 国语 stockpile spanning
民谣(folk)/流行(pop) genre x 失恋(heartbreak)/治愈(healing) mood.
Follows the same catalog schema as build_stateverge_v4_zh_healing.py
(single category entry, prompt_variants list of full songs), but adds
precise Suno style strings (BPM/Key/instrumentation/production texture)
instead of the generic one-liner, per GitHub prompt-engineering research
(naqashmunir21/awesome-suno-prompts).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_music_v4_zh_folk_pop_mix_catalog.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

# (title, scene_id, scene_cn, genre, mood, style_string, quotes, lyrics)
TRACKS: list[tuple[str, str, str, str, str, str, list[str], str]] = [
    (
        "旧唱机",
        "old_record_player",
        "旧唱机",
        "folk",
        "heartbreak",
        "Chinese folk ballad, fingerpicked acoustic guitar, intimate breathy female vocals, "
        "sparse arrangement building to string swell in final chorus, tape warmth, "
        "BPM: 66, Key: A Minor",
        [
            "有些歌不能听，一听就回到那年夏天。",
            "唱机转得很慢，时间却好像更慢。",
            "你教我的和弦，我弹得比你还熟练了。",
            "旧唱片有划痕，跳过去的地方刚好是你的名字。",
            "怀念不是错，只是不该再等你回来。",
            "针尖落下的瞬间，心也跟着轻轻一颤。",
            "有些爱情，只活在B面。",
        ],
        """[Intro]

[Verse 1]
旧唱机蒙了灰 我把它擦干净
你留的那张碟 还在最上面
针尖落下去的时候 手有点抖
好像又回到 你在我身边的那年

[Pre-Chorus]
歌词都还记得 你却已经走远
音乐没有变 只是听的人变了

[Chorus]
旧唱机转啊转 转不回那年夏天
你的名字 卡在跳针的地方
我一遍遍地放 一遍遍地想
原来最难忘的 是回不去的时光

[Verse 2]
朋友说该扔了 我笑着没有回答
有些东西留着 不是为了伤心
只是怕有一天 连怎么想你都忘了
旧唱机陪着我 熬过这些夜晚

[Pre-Chorus]
歌词都还记得 你却已经走远
音乐没有变 只是听的人变了

[Chorus]
旧唱机转啊转 转不回那年夏天
你的名字 卡在跳针的地方
我一遍遍地放 一遍遍地想
原来最难忘的 是回不去的时光

[Bridge]
如果时间能倒转 我会不会不同
可惜唱片只会 一圈一圈往前走

[Chorus]
旧唱机转啊转 转不回那年夏天
你的名字 慢慢不再刺痛
我把它放下 却没把你忘记
原来最温柔的 是曾经拥有过

[Outro]
旧唱机还在转 声音渐渐轻
谢谢你 曾是我的夏天""",
    ),
    (
        "车站的长椅",
        "station_bench",
        "车站长椅",
        "folk",
        "heartbreak",
        "Chinese folk, acoustic guitar and soft cello, restrained male vocals, "
        "slow train-departure imagery, minimal percussion until final chorus, "
        "BPM: 62, Key: D Minor",
        [
            "月台的风很大，吹不散想留住你的念头。",
            "你说会写信，后来我们都没再提起。",
            "长椅坐久了，才知道有些人只是路过。",
            "火车开走的时候，连风都学会了道别。",
            "我没追上去，因为我知道追不上时间。",
            "有些告别，说了再见就是真的再也不见。",
        ],
        """[Intro]

[Verse 1]
车站的长椅 还是那个位置
我们坐过的地方 现在只有我自己
广播念着站名 一遍又一遍
你的车次早就 已经开走很远

[Pre-Chorus]
我说我会没事的 声音却有点抖
其实没那么容易 只是不想让你担忧

[Chorus]
车站的长椅 冷了又冷
我还在这里 等一个不会回来的人
风吹过站台 吹不散想念
原来目送 比挽留更难

[Verse 2]
后来我常来这里 不为等谁
只是想起 那年你也曾这样离开
月台灯亮起来 像那年一样
只是身边 换了寂寞在陪伴

[Pre-Chorus]
我说我会没事的 声音却有点抖
其实没那么容易 只是不想让你担忧

[Chorus]
车站的长椅 冷了又冷
我还在这里 等一个不会回来的人
风吹过站台 吹不散想念
原来目送 比挽留更难

[Bridge]
如果重来一次 我会不会开口
可惜车票 只能买单程的路口

[Outro]
车站的长椅 我起身离开
谢谢你陪我 走过那一段站台""",
    ),
    (
        "共用的歌单",
        "shared_playlist",
        "共用歌单",
        "folk",
        "heartbreak",
        "Chinese folk pop crossover, warm acoustic guitar with light electric undertone, "
        "delicate female vocals with slight vibrato, gentle build into full band chorus, "
        "BPM: 70, Key: E Minor",
        [
            "删歌单那晚，删掉的好像不只是歌。",
            "我们的歌单，现在只剩我一个人听。",
            "有些歌一响起，眼泪比旋律先到。",
            "退出共享的那一刻，才真的明白结束了。",
            "以后听到这首歌，还是会想起你。",
            "感谢你留下的歌单，教会我怎么想念一个人。",
            "音乐记得，比我们都久。",
        ],
        """[Intro]

[Verse 1]
手机里那个歌单 还挂着我们的名字
每一首歌 都是某一天的心情
你加的那首歌 我从来没听懂
直到分开以后 才听出了眼泪

[Pre-Chorus]
本来想删掉它 手指却停在半空
原来放下一个人 比想象中更难

[Chorus]
共用的歌单还在 只是不再共用
一个人循环 那些两个人的旋律
每一句歌词 都像是在问我
你有没有 也偶尔想起

[Verse 2]
朋友建议我 换一个新的歌单
可是新的歌 怎么唱得过我们的从前
我没删掉它 也没再往里加歌
就让它停在 我们最后一起听的那天

[Pre-Chorus]
本来想删掉它 手指却停在半空
原来放下一个人 比想象中更难

[Chorus]
共用的歌单还在 只是不再共用
一个人循环 那些两个人的旋律
每一句歌词 都像是在问我
你有没有 也偶尔想起

[Bridge]
后来我加了新歌 也留着旧的那些
原来记得和放下 从来不冲突

[Outro]
共用的歌单还在 慢慢有了新故事
谢谢你留下的旋律 陪我走到现在""",
    ),
    (
        "清晨的粥",
        "morning_porridge",
        "清晨厨房",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar and soft harmonica, gentle male vocals with slight rasp, "
        "front-porch storytelling feel, subtle strings entering second verse, "
        "BPM: 76, Key: G Major",
        [
            "一碗热粥，比很多道理都管用。",
            "妈妈煮的粥没有配方，只有耐心。",
            "清晨的厨房，是一天最安静的礼物。",
            "有人惦记你有没有吃早饭，是一种被爱的证据。",
            "慢慢喝完一碗粥，心里的急也跟着慢了下来。",
            "小小的暖，也能撑起一整天。",
        ],
        """[Intro]

[Verse 1]
天刚亮的厨房 飘着熟悉的香
妈妈在灶台前 慢慢搅着那锅粥
昨夜没睡好 心里堆着烦恼
一碗热粥端来 好像都被熨平了

[Pre-Chorus]
不用说太多话 她都已经懂了
生活的苦 慢慢煮成了甜

[Chorus]
清晨的一碗粥 冒着小小的暖
把昨天的累 都盛进了碗里面
喝下去的时候 心也跟着softly放晴
原来幸福 就是这样简单

[Verse 2]
长大以后离家 学会自己煮粥
才知道那份简单 藏着多少牵挂
如今我也慢慢 学会了照顾自己
每次喝粥的时候 都像回到那间厨房

[Pre-Chorus]
不用说太多话 时间已经教会我
生活的苦 慢慢煮成了甜

[Chorus]
清晨的一碗粥 冒着小小的暖
把昨天的累 都盛进了碗里面
喝下去的时候 心也跟着softly放晴
原来幸福 就是这样简单

[Bridge]
无论走多远 灶台的光还亮着
那碗粥的温度 一直留在心上

[Outro]
清晨的厨房 又飘起了香
谢谢那碗粥 教会我好好生活""",
    ),
    (
        "老巷口的猫",
        "alley_cat",
        "老巷口",
        "folk",
        "healing",
        "Chinese folk, nylon-string guitar and light hand percussion, soft conversational female vocals, "
        "unhurried tempo, warm afternoon-sunlight feel, "
        "BPM: 80, Key: C Major",
        [
            "一只不认识的猫，也能治好一整天的坏心情。",
            "它不问我为什么难过，只是安静地陪着。",
            "慢下来的时候，才看得见这些小小的温柔。",
            "陪伴不一定要说话，蹲下来就够了。",
            "老巷口的阳光，晒得人心里也暖。",
            "原来快乐可以这么小，小到只是一只猫。",
        ],
        """[Intro]

[Verse 1]
老巷口的墙角 趴着一只花猫
我蹲下来看它 它也抬头看我
今天有点累 心里堆着烦恼
它蹭了蹭我的手 好像在说没关系

[Pre-Chorus]
不需要说什么 陪伴已经足够
简单的温柔 悄悄治好了心口

[Chorus]
老巷口的阳光 洒在猫的背上
也洒在我 慢慢松开的肩膀上
原来快乐 不需要那么复杂
一只猫 一片光 就足够治愈这一天

[Verse 2]
后来我常来 这条安静的巷子
不为别的 只想再看看它
它也记得我 远远就跑过来
生活的重量 被这份小小的等待轻轻放下

[Pre-Chorus]
不需要说什么 陪伴已经足够
简单的温柔 悄悄治好了心口

[Chorus]
老巷口的阳光 洒在猫的背上
也洒在我 慢慢松开的肩膀上
原来快乐 不需要那么复杂
一只猫 一片光 就足够治愈这一天

[Bridge]
世界那么大 烦恼那么多
还好有这样 一个安静的角落

[Outro]
老巷口的猫 还在墙角晒太阳
谢谢它 陪我把心事都晒暖""",
    ),
    (
        "晒过太阳的被子",
        "sun_dried_blanket",
        "阳台晾晒",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft glockenspiel accents, tender female vocals, "
        "cozy domestic imagery, gentle dynamic swell into chorus, "
        "BPM: 72, Key: D Major",
        [
            "晒过太阳的被子，裹住的是踏实的安心。",
            "阳光的味道，是记忆里最简单的幸福。",
            "把烦恼摊在太阳下，好像也没那么重了。",
            "一个晴天，就能治好很多个阴天的心情。",
            "钻进暖被窝的瞬间，所有的不安都松开了。",
            "生活的答案，有时候就是晒晒太阳。",
        ],
        """[Intro]

[Verse 1]
阳台上的被子 晒了一整个下午
风把云都吹走 留下满满的阳光
最近有点累 心里也蒙了灰
把被子抱回来 好像连烦恼都晒干了

[Pre-Chorus]
不需要多大的道理 只要一点点暖
生活的答案 有时候就这么简单

[Chorus]
晒过太阳的被子 裹住了今晚
所有的不安 都被暖化成了平静
钻进去的瞬间 忘了白天的疲惫
原来幸福 就是这样一点点

[Verse 2]
妈妈总说 多晒晒太阳就好了
那时候不懂 现在才渐渐明白
阳光晒过的地方 连心情都变软
原来最好的治愈 一直都很简单

[Pre-Chorus]
不需要多大的道理 只要一点点暖
生活的答案 有时候就这么简单

[Chorus]
晒过太阳的被子 裹住了今晚
所有的不安 都被暖化成了平静
钻进去的瞬间 忘了白天的疲惫
原来幸福 就是这样一点点

[Bridge]
明天如果下雨 也没关系
被子里还留着 今天的阳光味道

[Outro]
晒过太阳的被子 陪我睡到天亮
谢谢这一点点暖 撑起了明天""",
    ),
    (
        "已读不回",
        "read_no_reply",
        "手机对话框",
        "pop",
        "heartbreak",
        "Mandopop ballad, piano-driven with subtle 808, raw emotional female vocals, "
        "verse restraint into soaring bridge, reverb-heavy chorus, "
        "BPM: 70, Key: D Minor",
        [
            "已读不回，是这个时代最安静的告别。",
            "两个字的已读，却要用好几天消化。",
            "我知道你看到了，只是不想回答了。",
            "对话框停在那里，像我们的关系一样。",
            "有些沉默，比拉黑还要伤人。",
            "我删掉了草稿箱里那句没敢发的话。",
            "原来最痛的，不是分手，是连解释都没有。",
        ],
        """[Intro]

[Verse 1]
消息发出去 那个已读跳出来
我盯着屏幕 等了整整一夜
你在线的时候 心跳得比平时快
可惜等来的 只有沉默的空白

[Pre-Chorus]
我编辑了又删 删了又重写
最后什么都没发 因为怕又被无视

[Chorus]
已读不回 是最安静的告别
不用说分手 我也懂了答案
对话框停在 那句没人回的晚安
原来爱最后 输给了沉默不言

[Verse 2]
朋友说别等了 道理我都明白
可是习惯太深 一时半会改不过来
手机亮起的瞬间 心还是会紧张
只是慢慢地 学会了自己扛

[Pre-Chorus]
我编辑了又删 删了又重写
最后什么都没发 因为怕又被无视

[Chorus]
已读不回 是最安静的告别
不用说分手 我也懂了答案
对话框停在 那句没人回的晚安
原来爱最后 输给了沉默不言

[Bridge]
如果有一天 你终于回复我
我大概 也已经学会不再等你

[Outro]
已读不回 慢慢变成了习惯
谢谢曾经的回复 温柔过我的世界""",
    ),
    (
        "共享定位",
        "shared_location",
        "地图定位",
        "pop",
        "heartbreak",
        "Mandopop, moody synth bed under acoustic guitar, breathy layered female vocals, "
        "modern minimalist verses opening into full-band chorus, "
        "BPM: 74, Key: F Minor",
        [
            "关掉共享定位那一刻，才算真正分开。",
            "地图上那个点，曾经是我最安心的坐标。",
            "我们不再需要知道 彼此在哪里了。",
            "定位关掉了，思念却还开着。",
            "有些关系的结束，藏在一个不起眼的开关里。",
            "原来分手最后的仪式，是这么安静。",
        ],
        """[Intro]

[Verse 1]
手机地图上 那个点还亮着
我总是习惯 看看你在哪个方向
后来才发现 这份安心是单向的
你早就已经 悄悄把它关上

[Pre-Chorus]
我盯着那个空白 不知道该说什么
原来结束 有时候连告别都省了

[Chorus]
共享定位关掉 是最后的信号
不用你开口 我也读懂了
从此你的方向 与我再无关
原来爱情的地图 只剩我一个人在导航

[Verse 2]
朋友问我怎么了 我说没什么
只是少了一个 可以确认安心的小小坐标
慢慢习惯了 一个人走过的路
不再需要谁 知道我在哪里彷徨

[Pre-Chorus]
我盯着那个空白 不知道该说什么
原来结束 有时候连告别都省了

[Chorus]
共享定位关掉 是最后的信号
不用你开口 我也读懂了
从此你的方向 与我再无关
原来爱情的地图 只剩我一个人在导航

[Bridge]
如果有一天 我们又重新分享
那大概是 我们都学会了释怀以后

[Outro]
共享定位关掉了 世界还是很大
谢谢你曾是 我唯一想知道方向的人""",
    ),
    (
        "婚礼请柬",
        "wedding_invitation",
        "婚礼请柬",
        "pop",
        "heartbreak",
        "Mandopop ballad, string section layered under piano, powerful controlled female vocals, "
        "slow build with dramatic key lift in final chorus, "
        "BPM: 68, Key: A Minor",
        [
            "收到你的请柬那天，我笑着说恭喜。",
            "原来祝福一个人，也需要很大的勇气。",
            "婚礼那天，我坐在最不起眼的角落。",
            "曾经以为主角会是自己，后来学会了退场。",
            "红色的请柬，装着我说不出口的过去。",
            "祝你幸福，这次是真心的。",
            "有些故事，注定只能陪你写到这一页。",
        ],
        """[Intro]

[Verse 1]
信箱里那张请柬 烫金的名字很陌生
拆开的瞬间 却认出熟悉的字迹
原来是你 要开始新的故事
我对着镜子 练习该有的表情

[Pre-Chorus]
恭喜两个字 说出来没有想象中难
只是深夜里 还是有一点点酸

[Chorus]
婚礼请柬上 写着你的名字
新娘不是我 我也慢慢能够面对
穿上最好看的衣服 去见证你的幸福
原来爱一个人 最后是学会祝福

[Verse 2]
婚礼那天 音乐很热闹
我举起酒杯 笑得比谁都真诚
原来我们的故事 早就翻过了那页
而你的新篇章 也与我再无关联

[Pre-Chorus]
恭喜两个字 说出来没有想象中难
只是深夜里 还是有一点点酸

[Chorus]
婚礼请柬上 写着你的名字
新娘不是我 我也慢慢能够面对
穿上最好看的衣服 去见证你的幸福
原来爱一个人 最后是学会祝福

[Bridge]
走出礼堂的时候 风很温柔
原来放下 也可以这样安静从容

[Outro]
婚礼请柬 我留作纪念收好
谢谢你 曾经出现在我的青春里""",
    ),
    (
        "深夜文字",
        "late_night_message",
        "备忘录",
        "pop",
        "healing",
        "Mandopop, warm synth pads and acoustic guitar layered, soothing mid-range vocals, "
        "uplifting but unhurried, sunrise feel, "
        "BPM: 82, Key: C Major",
        [
            "写给自己的一段话，也可以是最好的治愈。",
            "原谅自己，是最难也最值得的一课。",
            "深夜的文字，装着白天不敢说的脆弱。",
            "写下来之后，心好像轻了一点。",
            "对自己说声辛苦了，也是一种勇敢。",
            "明天的太阳，会带来一点点不一样。",
        ],
        """[Intro]

[Verse 1]
深夜的备忘录 打开又关上
终于鼓起勇气 写下今天的心情
辛苦了这一天 委屈没人诉说
先说给自己听 也是一种温柔

[Pre-Chorus]
不用假装坚强 这里没有人评判
写下来的重量 慢慢变得轻松

[Chorus]
深夜的文字 是写给自己的信
告诉那个疲惫的人 你已经很努力
不用完美 不用一直坚强
慢慢来 天亮总会到来

[Verse 2]
读回昨天写的字 忽然有点想哭
原来那时的自己 已经扛过了那么多
今天的心情 也认真写了下来
留给未来的我 一句加油的话

[Pre-Chorus]
不用假装坚强 这里没有人评判
写下来的重量 慢慢变得轻松

[Chorus]
深夜的文字 是写给自己的信
告诉那个疲惫的人 你已经很努力
不用完美 不用一直坚强
慢慢来 天亮总会到来

[Bridge]
窗外渐渐亮起 新的一天开始
把昨天的文字 轻轻地放下

[Outro]
深夜的文字 陪我走到天明
谢谢自己 一直没有放弃前行""",
    ),
    (
        "地铁末班车",
        "last_subway_train",
        "地铁站台",
        "pop",
        "healing",
        "Mandopop, mellow electric piano with light beat, warm reassuring vocals, "
        "city-at-night atmosphere, gentle groove without heaviness, "
        "BPM: 88, Key: G Major",
        [
            "赶上末班车的那一刻，庆幸自己没有放弃。",
            "深夜的地铁，装着一整天的疲惫和坚持。",
            "回家的路再远，也是值得庆祝的抵达。",
            "小小的顺利，也值得为自己鼓掌。",
            "末班车上安静的乘客，都在努力生活。",
            "平安到家，就是今天最好的结局。",
        ],
        """[Intro]

[Verse 1]
跑过长长的通道 赶上末班的车
车门关上的瞬间 松了一口气
今天很累 但总算撑到了现在
车厢很安静 像是给自己的奖励

[Pre-Chorus]
窗外的灯光 一闪一闪地退后
原来平凡的今天 也值得被记住

[Chorus]
末班车载着我 慢慢驶向家
每一站的灯光 都是小小的勇敢
不用轰轰烈烈 只要好好抵达
今天辛苦了 你已经做得很好

[Verse 2]
手机里没什么消息 心里却很踏实
学会了不再需要 谁来证明自己值得
末班车上的人 各自带着故事
我们都在努力 走完这一天的路

[Pre-Chorus]
窗外的灯光 一闪一闪地退后
原来平凡的今天 也值得被记住

[Chorus]
末班车载着我 慢慢驶向家
每一站的灯光 都是小小的勇敢
不用轰轰烈烈 只要好好抵达
今天辛苦了 你已经做得很好

[Bridge]
到站的广播响起 我笑着起身
原来这就是 生活给的小小礼物

[Outro]
末班车到站了 我平安回家
谢谢今天的自己 又走完了一程""",
    ),
    (
        "手机相册",
        "phone_photo_album",
        "旧照片",
        "pop",
        "healing",
        "Mandopop, acoustic guitar and warm strings, gentle nostalgic female vocals, "
        "peaceful looking-back tone rather than sad, soft dynamic lift into chorus, "
        "BPM: 78, Key: D Major",
        [
            "翻旧照片的时候，不再是心痛，而是微笑。",
            "原来时间真的会把伤口变成故事。",
            "谢谢曾经的自己，认真爱过一次。",
            "照片里的笑容是真的，遗憾也是真的，都值得被留着。",
            "放下不是忘记，是终于可以温柔地想起。",
            "回忆不再是包袱，而是路过的风景。",
        ],
        """[Intro]

[Verse 1]
翻开手机相册 看到那年的照片
以为会心痛 却发现自己在微笑
原来时间真的 悄悄治好了一些
那些以为过不去的 现在都过去了

[Pre-Chorus]
不是忘记了曾经 是终于学会了释怀
把遗憾也好好收好 当作路过的风景

[Chorus]
手机相册里 存着那年的自己
青涩又勇敢 认真爱过一次
现在的我 学会了温柔回望
谢谢那段时光 教会我如何成长

[Verse 2]
偶尔翻到那张 我们笑得最开心的
心里泛起一点点暖 不再是酸楚
原来最好的结局 不是忘记
而是可以笑着 谈起那段故事

[Pre-Chorus]
不是忘记了曾经 是终于学会了释怀
把遗憾也好好收好 当作路过的风景

[Chorus]
手机相册里 存着那年的自己
青涩又勇敢 认真爱过一次
现在的我 学会了温柔回望
谢谢那段时光 教会我如何成长

[Bridge]
合上相册的时候 风很温柔
原来释怀 就是这样安静的时刻

[Outro]
手机相册还在 装着那些从前
谢谢过去的自己 好好爱过一遍""",
    ),
]


def build() -> dict:
    variants = []
    for title, scene_id, scene_cn, genre, mood, style_string, quotes, lyrics in TRACKS:
        prompt = (
            f"Mandarin {genre} song titled {title}. {style_string}. "
            f"theme: {title}, scene: {scene_cn}, emotion: {mood}, "
            f"story id sv4-{BATCH_DATE}-{genre}-{mood}-{scene_id}, "
            "unique melody and lyrics only, natural fluent Mandarin, strong chorus hook, "
            "professional radio quality, no political content, no aggressive tone"
        )
        variants.append(
            {
                "title": title,
                "prompt": prompt,
                "style": style_string,
                "lyrics": lyrics,
                "quotes": quotes,
                "genre": genre,
                "emotion": mood,
                "scene": scene_id,
            }
        )

    entry = {
        "category": "sv_v4_zh_folk_pop_mix_00",
        "title": "StateVerge V4 ZH · folk/pop x heartbreak/healing · batch 1",
        "style": "StateVerge Music V4, Mandarin vocal, folk/pop mix, professional production",
        "prompt": variants[0]["prompt"],
        "no_vocals": False,
        "n_songs": 1,
        "wait_sec": 900,
        "target": 12,
        "submissions_per_round": 4,
        "submit_gap": 8,
        "batch_delay": 120,
        "prompt_variants": variants,
        "batch_version": "v4_zh",
        "genre": "folk_pop_mix",
    }
    return entry


def main() -> int:
    entry = build()
    OUT.write_text(json.dumps([entry], ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(entry['prompt_variants'])} tracks to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
