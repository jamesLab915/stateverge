#!/usr/bin/env python3
"""Build StateVerge Music V4 ZH — folk/pop x heartbreak/healing mix, batch 2 of ~8-9."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_music_v4_zh_folk_pop_mix_catalog_02.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

TRACKS: list[tuple[str, str, str, str, str, str, list[str], str]] = [
    (
        "旧毛衣",
        "old_sweater",
        "衣柜深处",
        "folk",
        "heartbreak",
        "Chinese folk ballad, warm nylon-string guitar, hushed intimate male vocals, "
        "slow builds with soft brush drums entering final chorus, "
        "BPM: 64, Key: E Minor",
        [
            "衣柜深处那件毛衣，还留着你的味道。",
            "舍不得穿，也舍不得丢。",
            "冬天到了，才发现最暖的季节已经过去。",
            "有些东西，穿上就会想起不该想的人。",
            "旧毛衣起了球，感情也是。",
            "留着它，好像还能留住一点点你。",
        ],
        """[Intro]

[Verse 1]
衣柜深处那件毛衣 是你织了很久的心意
线头有点松了 却没舍得拆
冬天风一吹 我又翻了出来
闻着熟悉的味道 心又酸了一下

[Pre-Chorus]
朋友说该扔了 我说再留一阵
其实我知道 只是不舍得而已

[Chorus]
旧毛衣还在 你却已经离开
穿上它的时候 像被你抱着一样
我知道该放下 却总是差一点
这件毛衣 裹着我没说完的想念

[Verse 2]
后来天更冷了 我还是没有穿
怕穿旧了它 连回忆也跟着旧了
把它叠好 放在最深的那一层
像把那段时光 也轻轻收了起来

[Pre-Chorus]
朋友说该扔了 我说再留一阵
其实我知道 只是不舍得而已

[Chorus]
旧毛衣还在 你却已经离开
穿上它的时候 像被你抱着一样
我知道该放下 却总是差一点
这件毛衣 裹着我没说完的想念

[Bridge]
也许明年冬天 我会织一件新的
把旧的好好收着 当作曾经的暖

[Outro]
旧毛衣还在 衣柜静静地关上
谢谢你织的那份温柔 曾经抱过我的冬天""",
    ),
    (
        "雨天的伞",
        "rainy_day_umbrella",
        "屋檐下",
        "folk",
        "heartbreak",
        "Chinese folk, acoustic guitar with light rain-stick percussion, tender restrained female vocals, "
        "quiet verses opening to fuller string arrangement in chorus, "
        "BPM: 60, Key: A Minor",
        [
            "一把伞下的距离，后来变成了两个方向。",
            "雨停了，我们也散了。",
            "你说会一直帮我撑伞，后来风把承诺吹跑了。",
            "下雨天最想你，因为那把伞还在我家。",
            "淋雨也没关系，只是不习惯没人等我。",
            "有些温柔，只借了一段时间。",
        ],
        """[Intro]

[Verse 1]
屋檐下躲雨的那天 你把伞递给了我
后来的每个雨天 我都会想起那把伞
它还放在门口 落了一层薄灰
我没舍得收起来 也没舍得再用

[Pre-Chorus]
雨滴打在窗台 像是谁在轻声提醒
有些人一转身 就成了回忆里的背影

[Chorus]
雨天的伞还在 你却已经走远
我一个人淋雨 也不觉得多委屈
只是偶尔想起 你替我撑伞的样子
原来最想念的 是那么小的一件事情

[Verse 2]
后来买了新伞 却总觉得不太一样
少了那份 不用开口就懂的默契
你的伞我留着 不是等你回来拿
只是想留一点 你曾经在乎过我的证据

[Pre-Chorus]
雨滴打在窗台 像是谁在轻声提醒
有些人一转身 就成了回忆里的背影

[Chorus]
雨天的伞还在 你却已经走远
我一个人淋雨 也不觉得多委屈
只是偶尔想起 你替我撑伞的样子
原来最想念的 是那么小的一件事情

[Bridge]
如果有一天 雨还没停你就回来
我大概还是会 把伞留给你

[Outro]
雨天的伞还在 屋檐下静静地站着
谢谢你曾经的遮挡 陪我走过那一段路""",
    ),
    (
        "生日蛋糕",
        "birthday_cake",
        "一个人的生日",
        "folk",
        "heartbreak",
        "Chinese folk pop crossover, gentle acoustic guitar with soft piano, warm but wistful female vocals, "
        "understated verses with a lifted, hopeful final chorus, "
        "BPM: 72, Key: F Major",
        [
            "一个人的生日蜡烛，也要认真吹灭。",
            "许愿的时候，还是习惯性想起你。",
            "蛋糕很甜，心里却有一点点涩。",
            "没有你的生日，也要好好爱自己。",
            "吹灭蜡烛的那一刻，也吹散了一点点执念。",
            "以后的生日，我要学着自己庆祝。",
        ],
        """[Intro]

[Verse 1]
蛋糕上的蜡烛 我一个人点亮
往年这个时候 你总会提前准备
今年换成自己 笨拙地插上蜡烛
镜子里的自己 也在努力地微笑

[Pre-Chorus]
许愿的瞬间 差点又念出你的名字
深吸一口气 换成了对自己的期许

[Chorus]
一个人的生日 蛋糕也很甜
吹灭蜡烛的时候 学着为自己许愿
没有谁陪伴 也可以很坦然
原来长大 就是学会自己庆祝这一天

[Verse 2]
朋友发来祝福 说会一起补过
我笑着回复 说自己其实也很好
原来一个人 也能把生日过得完整
不用谁的出席 才算是被爱着

[Pre-Chorus]
许愿的瞬间 差点又念出你的名字
深吸一口气 换成了对自己的期许

[Chorus]
一个人的生日 蛋糕也很甜
吹灭蜡烛的时候 学着为自己许愿
没有谁陪伴 也可以很坦然
原来长大 就是学会自己庆祝这一天

[Bridge]
明年的生日 也许会有新的人陪
但今天这份勇敢 我要先谢谢自己

[Outro]
生日蛋糕吃完了 心里暖暖的
谢谢自己 又勇敢地过了一年""",
    ),
    (
        "阳台上的多肉",
        "balcony_succulent",
        "阳台一角",
        "folk",
        "healing",
        "Chinese folk, light acoustic guitar with soft wind-chime texture, calm gentle male vocals, "
        "unhurried tempo, small joyful lift into chorus, "
        "BPM: 78, Key: C Major",
        [
            "养一盆多肉，也是在练习耐心。",
            "它不需要太多照顾，却总能长出新叶。",
            "看着它慢慢长大，心里也跟着安定。",
            "小小的绿意，是阳台最好的陪伴。",
            "生活很忙，但记得浇水的那一刻很安静。",
            "原来照顾好一株植物，也是照顾好自己的开始。",
        ],
        """[Intro]

[Verse 1]
阳台角落那盆多肉 是去年随手买的
没想到浇浇水 它就悄悄长大
最近工作很累 心里堆着杂乱
蹲下来看看它 忽然觉得没那么糟

[Pre-Chorus]
它不催我 也不需要我完美
只是安静地长 提醒我慢慢来

[Chorus]
阳台上的多肉 晒着小小的太阳
我也跟着它 学会慢慢生长
不用着急开花 不用急着长大
简单地活着 也是一种坚强

[Verse 2]
朋友说养点植物 能治好焦虑的心
我半信半疑 却真的慢慢感受到
每天看看它 变成了小小的仪式
原来照顾好它 也是在照顾好自己

[Pre-Chorus]
它不催我 也不需要我完美
只是安静地长 提醒我慢慢来

[Chorus]
阳台上的多肉 晒着小小的太阳
我也跟着它 学会慢慢生长
不用着急开花 不用急着长大
简单地活着 也是一种坚强

[Bridge]
它又长出新叶 我笑着拍了照片
原来生活的答案 就藏在这些小事里面

[Outro]
阳台上的多肉 静静地晒着太阳
谢谢它 教会我慢慢来也很好""",
    ),
    (
        "楼下的面馆",
        "noodle_shop",
        "深夜面馆",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft accordion accent, homely conversational male vocals, "
        "storytelling pace, gentle warmth building through the song, "
        "BPM: 74, Key: G Major",
        [
            "深夜的一碗面，装的是老板的体谅。",
            "老板不问原因，只多加了一个荷包蛋。",
            "热汤下肚，心里的委屈也化开了。",
            "陌生人的善意，有时候比朋友的安慰更暖。",
            "深夜的面馆，是城市里安静的港湾。",
            "吃完这碗面，明天又是新的一天。",
        ],
        """[Intro]

[Verse 1]
楼下的面馆 开到很晚很晚
今天心情不好 想找个地方坐坐
老板笑着问我 要不要加个蛋
我点点头 眼眶忽然有点酸

[Pre-Chorus]
他没多问什么 只是把面端来
热气模糊了眼睛 也模糊了委屈

[Chorus]
深夜的一碗面 冒着小小的暖
陌生人的体谅 治好了今天的难
吃完这碗面 心里也踏实了一点
原来温柔 就藏在这样的瞬间

[Verse 2]
后来常来这里 不只是因为饿
是想念这份 不用解释就懂的善意
老板记得我 不加香菜多加葱
这份小小的了解 也是一种被照顾

[Pre-Chorus]
他没多问什么 只是把面端来
热气模糊了眼睛 也模糊了委屈

[Chorus]
深夜的一碗面 冒着小小的暖
陌生人的体谅 治好了今天的难
吃完这碗面 心里也踏实了一点
原来温柔 就藏在这样的瞬间

[Bridge]
城市那么大 却有这样一盏灯
一直亮着 等每一个疲惫的人

[Outro]
楼下的面馆 灯还亮着
谢谢这碗面 陪我熬过今天的难""",
    ),
    (
        "公交卡余额",
        "transit_card_balance",
        "早高峰",
        "folk",
        "healing",
        "Chinese folk pop crossover, soft acoustic guitar with light claps, easygoing warm female vocals, "
        "playful but sincere tone, gentle build into a hopeful chorus, "
        "BPM: 84, Key: D Major",
        [
            "公交卡里剩的钱不多，日子却过得很踏实。",
            "小小的满足，藏在按时到站的公交车里。",
            "不用很有钱，也可以过得很安心。",
            "生活的稳定，有时候就是一张够用的公交卡。",
            "认真搭好每一趟车，也是认真生活的样子。",
            "简单的日子，也值得被好好珍惜。",
        ],
        """[Intro]

[Verse 1]
公交卡刷一下 余额不多也不少
刚好够我 坐到下一个月发薪水
早高峰的车厢 挤满赶路的人
我看着窗外 心里却很安定

[Pre-Chorus]
生活不需要 太多惊天动地
按时到站的日子 也很值得庆幸

[Chorus]
公交卡余额刚刚好 日子也刚刚好
不奢望太多 只想稳稳当当地过
每一趟车都准时 每一天都努力
简单的生活 也是我认真挑选的幸福

[Verse 2]
朋友总说要拼 要闯出大不同
我笑着点头 也在认真过自己的日子
不用和谁比较 我有我的节奏
一步一步走 也能走到想去的地方

[Pre-Chorus]
生活不需要 太多惊天动地
按时到站的日子 也很值得庆幸

[Chorus]
公交卡余额刚刚好 日子也刚刚好
不奢望太多 只想稳稳当当地过
每一趟车都准时 每一天都努力
简单的生活 也是我认真挑选的幸福

[Bridge]
车窗外的风景 一天天地变化
原来平凡的日子 也在悄悄发着光

[Outro]
公交卡又刷了一下 车缓缓开动
谢谢这平凡的一天 也很值得被好好过""",
    ),
    (
        "对话框的三个点",
        "typing_indicator",
        "聊天界面",
        "pop",
        "heartbreak",
        "Mandopop, minimal electric piano and subtle trap hi-hats, breathy anxious female vocals, "
        "tense verses releasing into a wide reverb chorus, "
        "BPM: 76, Key: F Minor",
        [
            "看着对话框跳出三个点，心跳都跟着加速。",
            "等了很久，最后却什么都没等到。",
            "那三个点消失的瞬间，比拉黑还让人难过。",
            "原来期待落空，是这个时代最日常的心碎。",
            "我们都学会了，假装不在意已读的时间。",
            "有些等待，注定等不到想要的答案。",
        ],
        """[Intro]

[Verse 1]
屏幕上跳出 那三个跳动的点
我盯着它 心跳莫名地加快
以为你要说什么 也许是抱歉
可是点点消失 什么都没有留下

[Pre-Chorus]
我把手机反扣 假装自己不在意
可是每隔几分钟 还是忍不住看一眼

[Chorus]
三个点跳了又停 停了又跳
我的心也跟着 上上下下地漂
最后什么都没有 只剩满屏空白
原来期待落空 是这样安静的心碎

[Verse 2]
朋友说别等了 道理我都懂
可是手指还是 不自觉地点开对话
学着把期待 一点点地收回来
原来长大 就是学会接受沉默

[Pre-Chorus]
我把手机反扣 假装自己不在意
可是每隔几分钟 还是忍不住看一眼

[Chorus]
三个点跳了又停 停了又跳
我的心也跟着 上上下下地漂
最后什么都没有 只剩满屏空白
原来期待落空 是这样安静的心碎

[Bridge]
也许有一天 我不会再盯着屏幕
那时候的自己 应该已经足够坚强

[Outro]
对话框安静下来 我放下了手机
谢谢这次心碎 教会我如何放手""",
    ),
    (
        "情侣套餐",
        "couples_meal_set",
        "餐厅角落",
        "pop",
        "heartbreak",
        "Mandopop ballad, piano and strings with subtle electronic textures, controlled emotional female vocals, "
        "restrained verses opening into a big, cinematic chorus, "
        "BPM: 66, Key: D Minor",
        [
            "点单时习惯性说了情侣套餐，才想起只有自己。",
            "一个人吃两人份，是最安静的心酸。",
            "服务员多问了一句，我笑着说没事。",
            "习惯很难改，就像很难不想你。",
            "菜单上的照片，还是我们常点的那份。",
            "一个人也要好好吃饭，这是我学会的第一课。",
        ],
        """[Intro]

[Verse 1]
走进熟悉的餐厅 习惯地说情侣套餐
服务员愣了一下 我才反应过来
只剩我一个人 却点了两人份
尴尬地笑了笑 说朋友待会就到

[Pre-Chorus]
其实哪有什么朋友 只有满桌的回忆
一个人吃完两份 是最安静的告别

[Chorus]
情侣套餐还是老样子 只是少了你
我一个人坐在 曾经我们的位置
学着好好吃饭 学着照顾自己
原来一个人 也要把生活过得完整

[Verse 2]
后来我换了新的餐厅 也换了新的习惯
不再点两人份 只点自己喜欢的那道菜
偶尔路过那家店 还是会想起你
但脚步不再停留 我已经学会了向前

[Pre-Chorus]
其实哪有什么朋友 只有满桌的回忆
一个人吃完两份 是最安静的告别

[Chorus]
情侣套餐还是老样子 只是少了你
我一个人坐在 曾经我们的位置
学着好好吃饭 学着照顾自己
原来一个人 也要把生活过得完整

[Bridge]
菜单翻到最后一页 我笑着合上
原来放下 就是从好好吃一顿饭开始

[Outro]
情侣套餐点完了 我一个人慢慢吃完
谢谢自己 学会了一个人也要好好生活""",
    ),
    (
        "朋友圈仅三天可见",
        "three_day_visibility",
        "社交动态",
        "pop",
        "heartbreak",
        "Mandopop, moody synths with acoustic guitar undertone, layered emotive female vocals, "
        "modern minimal verses building into a full, wide chorus, "
        "BPM: 72, Key: A Minor",
        [
            "把朋友圈设成三天可见，是最委婉的告别。",
            "不是想消失，只是不想被过去定义。",
            "你翻不到我们的故事了，这样也好。",
            "有些回忆，只适合留给自己。",
            "三天可见，是我给自己的一点点保护。",
            "关掉过去，才能好好走向以后。",
        ],
        """[Intro]

[Verse 1]
设置里那个开关 我犹豫了很久
最后还是按下了 三天可见的选项
不是想把你删除 只是不想再被看见
那些藏着你的照片 那些写着你的心情

[Pre-Chorus]
朋友问我怎么了 我说只是想清空
其实是想给自己 一个重新开始的理由

[Chorus]
朋友圈仅三天可见 是我最后的温柔
把过去都藏好 才能好好地往前走
不是遗忘曾经 只是想留一点空间
给现在的自己 一点点喘息的时间

[Verse 2]
后来的动态 都是新的心情
没有你的痕迹 也没有刻意的伪装
学着记录当下 而不是回望从前
原来清空 也是一种温柔的告别

[Pre-Chorus]
朋友问我怎么了 我说只是想清空
其实是想给自己 一个重新开始的理由

[Chorus]
朋友圈仅三天可见 是我最后的温柔
把过去都藏好 才能好好地往前走
不是遗忘曾经 只是想留一点空间
给现在的自己 一点点喘息的时间

[Bridge]
也许有一天 我会把它调回全部可见
那时候的故事 应该已经能笑着重看

[Outro]
朋友圈安静地更新着 新的一天开始
谢谢那三天可见 陪我完成了这次告别""",
    ),
    (
        "早餐店的老板娘",
        "breakfast_shop_owner",
        "街角早餐店",
        "pop",
        "healing",
        "Mandopop, warm acoustic guitar with light brass accent, cheerful conversational female vocals, "
        "upbeat but gentle groove, sunny morning feel, "
        "BPM: 92, Key: C Major",
        [
            "老板娘记得我的口味，是这个城市给我的温柔。",
            "一句「老样子」，是最踏实的安全感。",
            "陌生的城市，因为一份熟悉的早餐变得亲切。",
            "小小的被记得，也是一种被爱着的感觉。",
            "认真生活的人，连早餐都吃得很认真。",
            "谢谢那些记得我们的陌生人。",
        ],
        """[Intro]

[Verse 1]
街角的早餐店 老板娘笑着招呼
不用开口点单 她已经记得我的口味
豆浆要少糖 煎蛋要嫩一点
这份被记得的感觉 让异乡也有了温度

[Pre-Chorus]
陌生的城市 因为这一句熟悉的问候
忽然觉得 自己也被这里温柔接纳

[Chorus]
早餐店的老板娘 记得我的老样子
一句简单的问候 治好了想家的时刻
原来被记得 就是最好的礼物
让每个平凡的早晨 都闪着光

[Verse 2]
后来我也认识了 她家孩子的名字
我们聊着家常 像多年的老朋友
生活的温暖 有时候就这么简单
一份早餐 一句问候 足够撑起一整天

[Pre-Chorus]
陌生的城市 因为这一句熟悉的问候
忽然觉得 自己也被这里温柔接纳

[Chorus]
早餐店的老板娘 记得我的老样子
一句简单的问候 治好了想家的时刻
原来被记得 就是最好的礼物
让每个平凡的早晨 都闪着光

[Bridge]
城市那么大 幸好有这样一个角落
记得我的口味 也记得我的存在

[Outro]
早餐店的招牌 又亮起了灯
谢谢老板娘 让异乡也有了家的感觉""",
    ),
    (
        "健身环的进度条",
        "fitness_ring_progress",
        "客厅角落",
        "pop",
        "healing",
        "Mandopop, bright synth pads with light acoustic guitar, energetic but warm female vocals, "
        "steady uplifting groove, small-victory feel, "
        "BPM: 96, Key: G Major",
        [
            "健身环上完成的进度条，是今天最实在的成就感。",
            "不用变瘦，先学会好好照顾自己的身体。",
            "流汗的十分钟，比刷十分钟手机更快乐。",
            "微小的坚持，累积起来就是巨大的改变。",
            "运动完的疲惫，是一种舒服的疲惫。",
            "为自己鼓掌，就从完成今天的运动开始。",
        ],
        """[Intro]

[Verse 1]
客厅角落的健身环 提醒我该动一动
本来不太情愿 却还是站了起来
十分钟的挥汗 心跳渐渐加快
进度条慢慢填满 心情也跟着轻快

[Pre-Chorus]
不是为了变瘦 只是想好好照顾自己
每一次坚持 都是给自己的礼物

[Chorus]
健身环的进度条 一点点地填满
微小的坚持 累积成今天的圆满
不用和谁比较 只要超越昨天
为这样的自己 认真鼓一次掌

[Verse 2]
朋友说健身很累 我笑着说值得
流汗以后的轻松 是别的方式给不了的
慢慢地 身体也学会了感谢我
这份坚持 是我送给自己最好的礼物

[Pre-Chorus]
不是为了变瘦 只是想好好照顾自己
每一次坚持 都是给自己的礼物

[Chorus]
健身环的进度条 一点点地填满
微小的坚持 累积成今天的圆满
不用和谁比较 只要超越昨天
为这样的自己 认真鼓一次掌

[Bridge]
明天继续加油 一天一天地进步
原来爱自己 就是这样具体的事情

[Outro]
健身环完成了今天的目标 我笑着坐下
谢谢自己 又认真照顾了自己一天""",
    ),
    (
        "阳台的晚风",
        "balcony_evening_breeze",
        "傍晚阳台",
        "pop",
        "healing",
        "Mandopop, airy synths layered with soft acoustic guitar, breezy relaxed female vocals, "
        "chill downtempo groove, golden-hour feel, "
        "BPM: 86, Key: A Major",
        [
            "傍晚的风，是一天里最温柔的休止符。",
            "什么都不做，站一会儿也很好。",
            "忙碌了一天，值得给自己十分钟的空白。",
            "晚风吹过来的时候，烦恼也跟着飘走了一点。",
            "生活需要留白，才装得下轻松。",
            "站在阳台上，才发现夕阳一直很美。",
        ],
        """[Intro]

[Verse 1]
下班回到家 走到阳台边站着
晚风吹过来 带走了一天的疲惫
夕阳染红了 对面楼的窗户
忽然觉得 今天也没那么糟糕

[Pre-Chorus]
不用看手机 不用想明天的事
就这样站着 让风替我把烦恼吹散

[Chorus]
阳台的晚风 轻轻地吹着
把白天的重量 一点点地卸下
不需要做什么 只要好好呼吸
原来放空 也是一种温柔的治愈

[Verse 2]
后来我常在 这个时间来阳台
不为别的 只想和自己待一会儿
生活很快 但这十分钟很慢
慢到刚好 能听见自己的心跳

[Pre-Chorus]
不用看手机 不用想明天的事
就这样站着 让风替我把烦恼吹散

[Chorus]
阳台的晚风 轻轻地吹着
把白天的重量 一点点地卸下
不需要做什么 只要好好呼吸
原来放空 也是一种温柔的治愈

[Bridge]
夕阳慢慢沉下去 星星渐渐亮起
这一天 也算温柔地结束了

[Outro]
阳台的晚风还在吹 我转身走进屋里
谢谢这十分钟 陪我把心情放晴""",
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
        "category": "sv_v4_zh_folk_pop_mix_01",
        "title": "StateVerge V4 ZH · folk/pop x heartbreak/healing · batch 2",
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
