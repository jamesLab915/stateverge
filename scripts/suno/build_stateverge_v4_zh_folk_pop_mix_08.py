#!/usr/bin/env python3
"""Build StateVerge Music V4 ZH — folk/pop x heartbreak/healing mix, batch 8 (final, 16 songs to reach 100)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_music_v4_zh_folk_pop_mix_catalog_08.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

TRACKS: list[tuple[str, str, str, str, str, str, list[str], str]] = [
    (
        "老式相机的胶卷",
        "old_camera_film_roll",
        "抽屉深处",
        "folk",
        "heartbreak",
        "Chinese folk ballad, warm acoustic guitar with soft music-box texture, "
        "hushed nostalgic female vocals, patient build into a tender final chorus, "
        "BPM: 65, Key: F Major",
        [
            "没冲洗的胶卷，锁着我们最后的样子。",
            "冲洗店的老板说，这种胶卷已经很少见了。",
            "照片洗出来那天，心情比想象中复杂。",
            "有些画面，直到显影才知道有多珍贵。",
            "胶卷比记忆更诚实，一格一格都算数。",
            "谢谢那卷胶卷，留住了我们最后的夏天。",
        ],
        """[Intro]

[Verse 1]
抽屉深处那卷胶卷 一直没有冲洗
是我们最后一次旅行 用老相机拍下的
这些年一直放着 没有勇气打开
直到今天 才鼓起勇气送去冲洗

[Pre-Chorus]
照片一张张显影 你的笑容渐渐清晰
原来记忆没有骗我 那时我们真的很好

[Chorus]
老式相机的胶卷 冲洗出最后的画面
定格的笑容 比后来的争吵更真实
谢谢那次旅行 让美好有了具体的形状
即使故事结束 照片依然温柔如初

[Verse 2]
把照片整理好 放进相册的最后一页
不是为了念念不忘 是想认真地告别
原来最好的纪念 不是删除而是好好收藏
让那段时光 安静地留在过去

[Pre-Chorus]
照片一张张显影 你的笑容渐渐清晰
原来记忆没有骗我 那时我们真的很好

[Chorus]
老式相机的胶卷 冲洗出最后的画面
定格的笑容 比后来的争吵更真实
谢谢那次旅行 让美好有了具体的形状
即使故事结束 照片依然温柔如初

[Bridge]
相册合上的瞬间 心里很平静
原来放下 就是带着感激往前走

[Outro]
胶卷冲洗完了 记忆也有了归处
谢谢那卷胶卷 记录了我们最好的样子""",
    ),
    (
        "共同取的宠物名字",
        "shared_pet_name",
        "客厅地板",
        "folk",
        "heartbreak",
        "Chinese folk, gentle acoustic guitar with soft paw-step percussion texture, "
        "tender warm female vocals, easygoing pace with an accepting chorus, "
        "BPM: 76, Key: D Major",
        [
            "分手后争论最激烈的，是这只猫该跟谁。",
            "它的名字是我们一起取的，叫起来还是会想起你。",
            "宠物不懂离别，只知道谁在认真爱它。",
            "照顾它的责任，成了我唯一坚持的约定。",
            "它趴在我腿上的时候，好像也在安慰我。",
            "谢谢这只猫，陪我熬过了最难的那段日子。",
        ],
        """[Intro]

[Verse 1]
客厅地板上 猫咪趴着晒太阳
它的名字 是我们一起取的
分开的时候 争论了很久归属
最后它留在我这里 继续被认真照顾

[Pre-Chorus]
叫它名字的时候 偶尔会想起你
但这份想念 渐渐变得云淡风轻

[Chorus]
共同取的名字 如今只有我在叫
它不懂离别 只知道被爱着长大
我接过了 照顾它的这份责任
原来爱 可以这样延续下去

[Verse 2]
它渐渐长大 也渐渐更依赖我
陪着我度过 很多个安静的夜晚
原来照顾一只小生命 也是治愈自己
它给的陪伴 比想象中更加珍贵

[Pre-Chorus]
叫它名字的时候 偶尔会想起你
但这份想念 渐渐变得云淡风轻

[Chorus]
共同取的名字 如今只有我在叫
它不懂离别 只知道被爱着长大
我接过了 照顾它的这份责任
原来爱 可以这样延续下去

[Bridge]
它蹭着我的手 满足地打着呼噜
谢谢这份陪伴 治愈了孤单的时光

[Outro]
猫咪安静地睡着 阳光洒满客厅
谢谢那个名字 也谢谢一直留下的陪伴""",
    ),
    (
        "共同的婚纱照底片",
        "wedding_photo_negatives",
        "储物柜深处",
        "folk",
        "heartbreak",
        "Chinese folk pop crossover, restrained acoustic guitar with soft strings, "
        "controlled aching female vocals, slow build into a cathartic, releasing chorus, "
        "BPM: 62, Key: A Minor",
        [
            "还没来得及办婚礼，婚纱照却已经拍好了。",
            "底片锁在柜子最深处，像锁住了一段不能提起的约定。",
            "白纱裙很美，故事却没能走到最后。",
            "有些照片，注定只能是遗憾的证据。",
            "烧掉还是留着，成了最难的选择题。",
            "谢谢那次拍摄，让我们美好过那一天。",
        ],
        """[Intro]

[Verse 1]
储物柜深处 锁着一盒婚纱照
本该是幸福的开始 如今却成了遗憾
白色的婚纱很美 笑容也很真实
只是故事最后 没有走到我们以为的结局

[Pre-Chorus]
朋友问要不要烧掉它们 我沉默了很久
有些美好 就算结束了也值得被留存

[Chorus]
婚纱照的底片 锁着未完成的约定
那天的幸福 是真实存在过的瞬间
不是遗憾没有结婚 是感恩曾经那么相爱
谢谢那次拍摄 记录了我们最美的样子

[Verse 2]
后来我把它们 收进了最深的箱子
不是执念 是对那段感情的尊重
人生的道路 本就有很多种可能
谢谢那段经历 让我更懂得爱与被爱

[Pre-Chorus]
朋友问要不要烧掉它们 我沉默了很久
有些美好 就算结束了也值得被留存

[Chorus]
婚纱照的底片 锁着未完成的约定
那天的幸福 是真实存在过的瞬间
不是遗憾没有结婚 是感恩曾经那么相爱
谢谢那次拍摄 记录了我们最美的样子

[Bridge]
箱子合上的瞬间 心里渐渐平静
原来释怀 就是带着感激说再见

[Outro]
储物柜静静地关上 心情也渐渐晴朗
谢谢那段感情 教会我如何温柔地告别""",
    ),
    (
        "手写食谱本",
        "handwritten_recipe_book",
        "厨房抽屉",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft harmonica, gentle grounded female vocals, "
        "homely storytelling pace, tender uplifting chorus, "
        "BPM: 74, Key: G Major",
        [
            "妈妈的手写食谱，是最有温度的传承。",
            "照着食谱做的第一道菜，是想家的滋味。",
            "字迹或许潦草，但每一步都写满了用心。",
            "学会一道菜，也是学会了一份牵挂。",
            "食谱本翻旧了，味道却越来越熟悉。",
            "谢谢这本食谱，让远方的家也能被复刻。",
        ],
        """[Intro]

[Verse 1]
厨房抽屉里 那本手写的食谱
是妈妈临走前 一笔一划写给我的
字迹有点潦草 却写满了她的用心
照着步骤慢慢做 厨房飘起熟悉的香

[Pre-Chorus]
第一次做成功的时候 差点掉下眼泪
原来这份味道 早就刻在了心里

[Chorus]
手写的食谱本 传承着妈妈的味道
每一道菜 都是浓浓的牵挂
远方的家 因为这本食谱变得触手可及
谢谢这份用心 让思念有了具体的滋味

[Verse 2]
如今我也学着 把喜欢的菜谱写下来
留给未来的自己 也留给身边的人
这份传承 是最朴素也最珍贵的礼物
原来爱 可以这样一代一代地延续

[Pre-Chorus]
第一次做成功的时候 差点掉下眼泪
原来这份味道 早就刻在了心里

[Chorus]
手写的食谱本 传承着妈妈的味道
每一道菜 都是浓浓的牵挂
远方的家 因为这本食谱变得触手可及
谢谢这份用心 让思念有了具体的滋味

[Bridge]
厨房飘着熟悉的香气 心里也格外温暖
谢谢这本食谱 让爱有了传承的方式

[Outro]
食谱本合上放回抽屉 厨房渐渐安静
谢谢妈妈的用心 让家的味道从未走远""",
    ),
    (
        "小区快递驿站",
        "package_pickup_station",
        "快递驿站",
        "folk",
        "healing",
        "Chinese folk pop crossover, light acoustic guitar with soft percussion, cheerful conversational vocals, "
        "everyday-life pace, small warm uplifting chorus, "
        "BPM: 86, Key: C Major",
        [
            "快递驿站老板的一句吃了吗，是异乡的小温暖。",
            "取快递的路上，也能收获意外的好心情。",
            "陌生人之间的善意，构成了城市温柔的底色。",
            "简单的问候，是最朴素也最有效的治愈。",
            "生活的美好，藏在这些不起眼的日常里。",
            "谢谢这个驿站，让平凡的取件也变得温馨。",
        ],
        """[Intro]

[Verse 1]
小区门口的快递驿站 老板总是笑脸相迎
取快递的时候 随口问一句吃饭了吗
简单的关心 却让异乡多了一点温度
这份朴素的善意 治愈了漂泊的心

[Pre-Chorus]
不需要多深的交情 一句问候就足够
生活的温暖 藏在这些平凡的相遇

[Chorus]
快递驿站的老板 记得每个熟客的样子
一句简单的问候 拉近了陌生的距离
城市那么大 却有这样温暖的角落
谢谢这些善意 治愈了忙碌的每一天

[Verse 2]
渐渐地我也 会主动和老板聊几句
分享彼此的生活 像认识很久的朋友
这份简单的联结 让平凡的日子有了温度
原来幸福 就藏在这些细微的日常里

[Pre-Chorus]
不需要多深的交情 一句问候就足够
生活的温暖 藏在这些平凡的相遇

[Chorus]
快递驿站的老板 记得每个熟客的样子
一句简单的问候 拉近了陌生的距离
城市那么大 却有这样温暖的角落
谢谢这些善意 治愈了忙碌的每一天

[Bridge]
拿着包裹走出驿站 心情格外舒畅
谢谢这份温暖 让异乡也有了归属感

[Outro]
驿站的灯还亮着 迎接下一个取件的人
谢谢这份朴素的善意 温暖了平凡的生活""",
    ),
    (
        "旧手表的滴答声",
        "old_watch_ticking",
        "床头柜",
        "pop",
        "heartbreak",
        "Mandopop ballad, minimal piano with subtle clock-tick percussion, restrained aching female vocals, "
        "sparse verses building into an emotional, wide chorus, "
        "BPM: 63, Key: D Minor",
        [
            "旧手表停了，时间却没有真的停下来。",
            "滴答声曾经是安眠曲，现在是提醒的钟声。",
            "你送的手表，走得比我们的感情更久。",
            "上发条的习惯，是最后剩下的仪式感。",
            "有些声音，比语言更让人念念不忘。",
            "谢谢那块手表，滴答走过我们最好的时光。",
        ],
        """[Intro]

[Verse 1]
床头柜上那块旧手表 是你送我的礼物
每晚滴答的声音 曾经是我最好的安眠曲
如今你已经离开 表还在继续走着
滴答声依然清晰 却听得有点心酸

[Pre-Chorus]
每天睡前上发条 已经成了习惯
好像这样做 就还留着一点你的痕迹

[Chorus]
旧手表的滴答声 走过我们的曾经
时间没有停下 感情却已经结束
不是舍不得那块表 是舍不得那份陪伴
谢谢它陪着我 记录过我们最好的时光

[Verse 2]
后来我渐渐地 习惯了这份滴答声
不再听出心酸 只听出岁月静好
它依然准时地走着 提醒我时间在往前
原来放下过去 也可以这样安静从容

[Pre-Chorus]
每天睡前上发条 已经成了习惯
好像这样做 就还留着一点你的痕迹

[Chorus]
旧手表的滴答声 走过我们的曾经
时间没有停下 感情却已经结束
不是舍不得那块表 是舍不得那份陪伴
谢谢它陪着我 记录过我们最好的时光

[Bridge]
滴答声依然继续 陪着我度过每一夜
原来时间会带走遗憾 也会带来平静

[Outro]
手表安静地走着 房间格外安静
谢谢那块手表 滴答走过我们最好的曾经""",
    ),
    (
        "备胎伞架上的伞",
        "spare_umbrella_rack",
        "玄关",
        "pop",
        "heartbreak",
        "Mandopop, moody electric piano with subtle synth pad, wistful reflective female vocals, "
        "quiet verses opening into a contemplative, warm chorus, "
        "BPM: 68, Key: F Major",
        [
            "玄关伞架上那把伞，是你落下没拿走的。",
            "下雨天犹豫要不要用它，最后还是拿了自己的。",
            "有些东西留着，是舍不得也是习惯。",
            "伞架上的空位，渐渐被新的伞填满。",
            "旧物的去留，是分手后最琐碎的功课。",
            "谢谢那把伞，曾经陪你我一起躲过雨。",
        ],
        """[Intro]

[Verse 1]
玄关伞架上 还立着你落下的那把伞
下雨天路过 犹豫了一下要不要用它
最后还是拿了 自己的那把出门
你的伞 就这样安静地留在原地

[Pre-Chorus]
不是没有勇气用它 是怕想起太多曾经
有些东西留着 只是需要一点时间告别

[Chorus]
备胎伞架上的伞 见证过我们的曾经
如今静静地立着 像是被遗忘的角落
不急着处理它 就让时间慢慢decide
原来放下 也可以这样不慌不忙

[Verse 2]
后来我买了新伞 伞架渐渐地热闹起来
你的那把 依然安静地立在旁边
不是刻意留恋 只是没想好如何告别
或许某天 我会把它捐赠出去

[Pre-Chorus]
不是没有勇气用它 是怕想起太多曾经
有些东西留着 只是需要一点时间告别

[Chorus]
备胎伞架上的伞 见证过我们的曾经
如今静静地立着 像是被遗忘的角落
不急着处理它 就让时间慢慢decide
原来放下 也可以这样不慌不忙

[Bridge]
雨停了 伞架上的伞依然安静
原来有些告别 不需要多隆重的仪式

[Outro]
玄关的灯亮着 伞架静静地立着
谢谢那把伞 曾经陪我们躲过风雨""",
    ),
    (
        "情侣手环解锁密码",
        "couple_bracelet_unlock",
        "手腕上",
        "pop",
        "heartbreak",
        "Mandopop, minimal synth with soft piano, breathy intimate female vocals, "
        "sparse opening building into an emotional, reverb-drenched chorus, "
        "BPM: 66, Key: A Minor",
        [
            "情侣手环的解锁密码，是我们的纪念日。",
            "分手后忘了改，每次解锁都是一次提醒。",
            "小小的数字，藏着大大的心事。",
            "改密码的那一刻，是真正的告别仪式。",
            "有些习惯，需要主动打破才能真正放下。",
            "谢谢那个密码，曾经是我们独有的秘密。",
        ],
        """[Intro]

[Verse 1]
手腕上的智能手环 密码还是我们的纪念日
每次解锁的瞬间 都要想起那个数字
分手这么久了 却一直没有勇气去改
好像改了密码 就真的把你彻底删除

[Pre-Chorus]
朋友说这有什么难的 改一下就好
可是每一次尝试 手指都在数字前犹豫

[Chorus]
情侣手环的密码 锁着我们的纪念日
终于鼓起勇气 换成了新的数字组合
不是要抹去回忆 是要给自己重新开始
原来放下 是从改一个密码开始

[Verse 2]
新密码设置好的瞬间 忽然觉得很轻松
原来那些以为很难的事 真正做了也没那么难
生活渐渐地 有了新的节奏和方向
我也慢慢学会 好好地照顾自己

[Pre-Chorus]
朋友说这有什么难的 改一下就好
可是每一次尝试 手指都在数字前犹豫

[Chorus]
情侣手环的密码 锁着我们的纪念日
终于鼓起勇气 换成了新的数字组合
不是要抹去回忆 是要给自己重新开始
原来放下 是从改一个密码开始

[Bridge]
新的密码只有自己知道 心里格外坦然
原来告别 可以这样具体又简单

[Outro]
手环屏幕亮起 显示着新的时间
谢谢那段回忆 也谢谢重新开始的自己""",
    ),
    (
        "小区遛狗认识的朋友",
        "dog_walking_friend",
        "小区花园",
        "pop",
        "healing",
        "Mandopop, warm acoustic guitar with light beat, cheerful easygoing female vocals, "
        "friendly everyday groove, uplifting warm chorus, "
        "BPM: 90, Key: G Major",
        [
            "遛狗认识的朋友，是生活给的意外惊喜。",
            "两只狗玩耍的时候，两个人也成了朋友。",
            "简单的爱好，也能带来真挚的友情。",
            "陌生人因为共同的喜欢，变成了熟悉的伙伴。",
            "生活的美好，常常藏在这些意外的相遇里。",
            "谢谢那次遛狗，让孤单的日子多了陪伴。",
        ],
        """[Intro]

[Verse 1]
小区花园里遛狗 两只狗互相追逐嬉戏
我们站在一旁 尴尬又自然地聊了起来
从狗狗的品种 聊到各自的生活
不知不觉间 竟然聊了整整一个下午

[Pre-Chorus]
原来陌生人之间 也能这样自然熟络
一次简单的相遇 意外收获了真挚的友情

[Chorus]
遛狗认识的朋友 成了生活的小惊喜
两只狗的友谊 带来了两个人的陪伴
孤单的日子 因为这份友情变得热闹
原来治愈 就藏在这些意外的相遇里

[Verse 2]
后来我们约着 每天固定时间遛狗
生活因为这份友情 多了期待和快乐
狗狗成了最好的媒人 拉近了陌生的距离
这份简单的缘分 是生活给的温柔礼物

[Pre-Chorus]
原来陌生人之间 也能这样自然熟络
一次简单的相遇 意外收获了真挚的友情

[Chorus]
遛狗认识的朋友 成了生活的小惊喜
两只狗的友谊 带来了两个人的陪伴
孤单的日子 因为这份友情变得热闹
原来治愈 就藏在这些意外的相遇里

[Bridge]
夕阳下两个人两只狗 笑声传遍花园
谢谢这份缘分 温暖了平凡的日常

[Outro]
遛狗的时间到了 我们笑着挥手道别
谢谢这次相遇 让生活多了一份美好的陪伴""",
    ),
    (
        "重新粉刷的墙面",
        "freshly_painted_wall",
        "客厅",
        "pop",
        "healing",
        "Mandopop, bright synth pads with acoustic guitar, hopeful confident female vocals, "
        "steady optimistic groove, uplifting fresh-start chorus, "
        "BPM: 94, Key: A Major",
        [
            "重新粉刷的墙面，是给生活的一次重启。",
            "选一个喜欢的颜色，也是选择一种新的心情。",
            "刷墙的过程很累，但看到成果很值得。",
            "改变环境，也是改变心态的开始。",
            "新的墙面，装载着新的期待和故事。",
            "谢谢这次改造，让家有了全新的模样。",
        ],
        """[Intro]

[Verse 1]
客厅的墙面 换上了喜欢的颜色
拿起刷子 一笔一笔认真地涂刷
汗水流下来 却觉得格外充实
旧的痕迹 被崭新的颜色覆盖

[Pre-Chorus]
改变一面墙 好像也改变了心情
原来给生活一点新意 就这么简单

[Chorus]
重新粉刷的墙面 是给自己的新起点
选一种喜欢的颜色 装点崭新的生活
不用等到万事俱备 现在就可以开始
原来治愈 就是这样主动的改变

[Verse 2]
朋友来家里做客 都惊喜于这个变化
我笑着说 这是送给自己的礼物
生活需要一点主动的改变 才不会一成不变
原来幸福 可以自己动手创造

[Pre-Chorus]
改变一面墙 好像也改变了心情
原来给生活一点新意 就这么简单

[Chorus]
重新粉刷的墙面 是给自己的新起点
选一种喜欢的颜色 装点崭新的生活
不用等到万事俱备 现在就可以开始
原来治愈 就是这样主动的改变

[Bridge]
阳光洒在新墙上 整个房间都亮堂起来
谢谢这次改造 给生活带来全新的开始

[Outro]
客厅焕然一新 我满意地环顾四周
谢谢自己的勇敢 主动开启了崭新的篇章""",
    ),
    (
        "深夜的电台节目",
        "midnight_radio_show",
        "车里的收音机",
        "pop",
        "healing",
        "Mandopop, warm electric piano with soft ambient pad, soothing gentle female vocals, "
        "relaxed late-night groove, comforting reflective chorus, "
        "BPM: 76, Key: D Major",
        [
            "深夜电台的声音，是陪伴失眠人的温柔存在。",
            "主持人的话语，像是专门说给自己听的。",
            "陌生人的故事，也能治愈自己的孤单。",
            "深夜的电波，连接着无数个相似的心情。",
            "认真听完一档节目，也是一种自我陪伴。",
            "谢谢那个电台，陪我度过很多个失眠的夜晚。",
        ],
        """[Intro]

[Verse 1]
深夜开车回家 打开车里的收音机
主持人温柔的声音 讲述着别人的故事
听着听着 忽然觉得没那么孤单
原来这个深夜 还有很多人和我一样醒着

[Pre-Chorus]
电波连接着 无数个相似的心情
陌生人的陪伴 也能治愈失眠的夜晚

[Chorus]
深夜的电台节目 是温柔的陪伴
主持人的声音 治愈了孤独的心情
不需要认识彼此 也能感受到理解
原来治愈 可以来自陌生的声音

[Verse 2]
后来我也养成了 听深夜电台的习惯
不为别的 只想感受这份安静的陪伴
生活的疲惫 在这些声音里慢慢化开
原来一个人 也可以拥有温柔的夜晚

[Pre-Chorus]
电波连接着 无数个相似的心情
陌生人的陪伴 也能治愈失眠的夜晚

[Chorus]
深夜的电台节目 是温柔的陪伴
主持人的声音 治愈了孤独的心情
不需要认识彼此 也能感受到理解
原来治愈 可以来自陌生的声音

[Bridge]
节目渐渐进入尾声 夜色也渐渐深了
谢谢这份声音 陪我度过安静的夜晚

[Outro]
车缓缓停在楼下 收音机还在低声播放
谢谢那个电台 治愈了无数个孤单的深夜""",
    ),
    (
        "手机步数排行榜",
        "phone_step_count_ranking",
        "微信运动",
        "pop",
        "healing",
        "Mandopop, bright energetic synths with acoustic guitar, playful confident female vocals, "
        "upbeat motivating groove, feel-good anthemic chorus, "
        "BPM: 100, Key: E Major",
        [
            "步数排行榜上的第一名，是给自己的小小骄傲。",
            "认真走路的每一步，都是对生活的认真。",
            "微小的坚持，也能带来大大的成就感。",
            "健康的生活方式，本身就是一种治愈。",
            "和朋友比拼步数，也是一种有趣的陪伴。",
            "谢谢这份坚持，让身体和心情都更加轻盈。",
        ],
        """[Intro]

[Verse 1]
微信运动弹出提醒 今天又是榜首
坚持走路的习惯 渐渐成了生活的一部分
不为了排名靠前 只是想认真生活
每一步的坚持 都让心情更加轻盈

[Pre-Chorus]
朋友们互相比拼 也互相打气鼓励
这份简单的竞争 意外地充满了乐趣

[Chorus]
步数排行榜的第一名 是给自己的骄傲
认真走过的每一步 都算数都值得
健康的生活方式 本身就是一种治愈
原来快乐 可以这样简单地获得

[Verse 2]
坚持了这么久 身体也变得更加轻盈
心情也跟着开朗 生活充满了活力
这份小小的目标 让日子有了盼头
原来自律 也可以是快乐的事情

[Pre-Chorus]
朋友们互相比拼 也互相打气鼓励
这份简单的竞争 意外地充满了乐趣

[Chorus]
步数排行榜的第一名 是给自己的骄傲
认真走过的每一步 都算数都值得
健康的生活方式 本身就是一种治愈
原来快乐 可以这样简单地获得

[Bridge]
今天的目标又完成了 心里满满的成就感
谢谢这份坚持 让生活充满了活力

[Outro]
手机屏幕显示今日达标 我笑着继续前行
谢谢自己的坚持 收获了健康又快乐的每一天""",
    ),
    (
        "旧书页里夹的枫叶",
        "pressed_maple_leaf",
        "书页之间",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft strings, gentle nostalgic female vocals, "
        "unhurried tender pace, peaceful uplifting chorus, "
        "BPM: 71, Key: D Major",
        [
            "书页里夹的枫叶，是秋天留给春天的信。",
            "翻到那片枫叶，会想起当时捡拾它的心情。",
            "简单的收藏，是留住美好瞬间的方式。",
            "时间会让颜色褪去，记忆却依然鲜明。",
            "认真感受季节的更替，也是一种生活的仪式感。",
            "谢谢那片枫叶，记住了那个美好的秋天。",
        ],
        """[Intro]

[Verse 1]
翻开旧书 一片枫叶轻轻滑落
是去年秋天 随手夹进书页的记忆
颜色已经有些暗淡 形状却依然清晰
捡起它的瞬间 好像又回到那个秋天

[Pre-Chorus]
那时候的心情 简单又纯粹
一片落叶 也能装满整个下午的快乐

[Chorus]
书页里的枫叶 藏着季节的温柔
简单的收藏 留住了美好的瞬间
时间带走了颜色 却带不走那份心情
原来治愈 就是这样细腻的珍藏

[Verse 2]
如今每年秋天 我都会捡一片喜欢的叶子
夹进不同的书里 像是给时间写的信
翻开旧书的时候 总能遇见惊喜
原来生活的美好 需要这样用心地收集

[Pre-Chorus]
那时候的心情 简单又纯粹
一片落叶 也能装满整个下午的快乐

[Chorus]
书页里的枫叶 藏着季节的温柔
简单的收藏 留住了美好的瞬间
时间带走了颜色 却带不走那份心情
原来治愈 就是这样细腻的珍藏

[Bridge]
风吹过窗台 又落下一片新叶
生活的诗意 藏在这些细微的瞬间

[Outro]
枫叶重新夹回书页 合上书静静放好
谢谢这份收藏 留住了秋天最温柔的记忆""",
    ),
    (
        "共同暗恋的偶像",
        "shared_celebrity_crush",
        "追星群聊",
        "pop",
        "healing",
        "Mandopop, playful bright synths with light beat, cheerful energetic female vocals, "
        "fun upbeat groove, joyful fangirl-energy chorus, "
        "BPM: 108, Key: C Major",
        [
            "因为共同的偶像认识的朋友，友情比想象中更长久。",
            "追星的快乐，是纯粹又简单的幸福。",
            "为同一个人尖叫的瞬间，拉近了陌生人的距离。",
            "热爱本身，就是一种治愈的力量。",
            "追星群里的陪伴，是意想不到的温暖。",
            "谢谢这份共同的热爱，让生活多了很多快乐的瞬间。",
        ],
        """[Intro]

[Verse 1]
追星群聊里 大家为同一个人尖叫
因为这份共同的热爱 我们成了好朋友
分享着偶像的每一个消息 讨论得热火朝天
这份纯粹的快乐 治愈了平凡的日常

[Pre-Chorus]
陌生人因为热爱 变成了知心的伙伴
原来追星这件事 也能收获真挚的友情

[Chorus]
共同暗恋的偶像 是我们相遇的理由
一起尖叫一起期待 是最简单的快乐
生活很忙碌 但这份热爱从未消退
谢谢这份纯粹 治愈了忙碌的每一天

[Verse 2]
一起熬夜等新歌 一起讨论演唱会
这份共同的期待 让生活充满了色彩
即使只是追星 也认真地投入其中
原来热爱本身 就是最好的治愈良药

[Pre-Chorus]
陌生人因为热爱 变成了知心的伙伴
原来追星这件事 也能收获真挚的友情

[Chorus]
共同暗恋的偶像 是我们相遇的理由
一起尖叫一起期待 是最简单的快乐
生活很忙碌 但这份热爱从未消退
谢谢这份纯粹 治愈了忙碌的每一天

[Bridge]
群里又传来新消息 大家兴奋地讨论着
这份简单的快乐 是生活最好的调味剂

[Outro]
追星群聊依然热闹 友情也越来越深厚
谢谢这份热爱 带来了这么多快乐的伙伴""",
    ),
    (
        "共同的班车站牌",
        "shared_bus_stop_sign",
        "上班路口",
        "pop",
        "heartbreak",
        "Mandopop, moody piano with subtle synth pad, restrained wistful female vocals, "
        "quiet verses building into a reflective, cinematic chorus, "
        "BPM: 67, Key: D Minor",
        [
            "曾经一起等的班车，现在只剩自己一个人。",
            "站牌没有变，等车的心情却完全不同了。",
            "习惯性地看两边，才想起不用再等谁了。",
            "有些路，注定只能一个人继续走。",
            "站台的风依旧，只是身边少了一个人。",
            "谢谢那些等车的清晨，陪我们开始过很多天。",
        ],
        """[Intro]

[Verse 1]
上班路口的站牌 还是那个位置
我们曾经并肩 等着同一班车
如今我一个人站着 习惯性地张望
才想起 已经不用等谁一起出发

[Pre-Chorus]
车来车往的路口 风还是那样吹着
只是这份等待 变成了独自的时光

[Chorus]
共同的班车站牌 记得我们的清晨
如今各自出发 走向不同的方向
不是遗憾没有同行 是感恩曾经陪伴
谢谢那些清晨 我们一起等待过的时光

[Verse 2]
后来我换了新的路线 不再经过那个站牌
偶尔想起 也只是浅浅一笑
生活总要向前 带着这些美好的记忆
一个人的路 也可以走得踏实自在

[Pre-Chorus]
车来车往的路口 风还是那样吹着
只是这份等待 变成了独自的时光

[Chorus]
共同的班车站牌 记得我们的清晨
如今各自出发 走向不同的方向
不是遗憾没有同行 是感恩曾经陪伴
谢谢那些清晨 我们一起等待过的时光

[Bridge]
车缓缓进站 我独自走上车
原来一个人的旅程 也可以很坦然

[Outro]
班车驶向远方 站牌渐渐远去
谢谢那些清晨 陪我们走过一段路""",
    ),
    (
        "深夜的自动贩卖机",
        "midnight_vending_machine",
        "写字楼大厅",
        "pop",
        "healing",
        "Mandopop, warm electric piano with light beat, cozy comforting female vocals, "
        "gentle late-night groove, small-comfort uplifting chorus, "
        "BPM: 80, Key: C Major",
        [
            "深夜的自动贩卖机，是加班人最后的小确幸。",
            "一罐热饮，暖的不只是手心。",
            "简单的选择，也能带来小小的满足感。",
            "深夜的灯光，照亮了疲惫的归途。",
            "犒劳自己不需要理由，一罐饮料就够了。",
            "谢谢那台贩卖机，陪伴过很多个加班的夜晚。",
        ],
        """[Intro]

[Verse 1]
写字楼大厅 那台自动贩卖机还亮着
加完班路过 投币选一罐热饮
暖暖的罐子握在手里 传来小小的满足
今天的疲惫 好像也被这份温暖融化

[Pre-Chorus]
不需要多复杂的犒劳 简单就很好
生活的小确幸 藏在这些细微的瞬间

[Chorus]
深夜的自动贩卖机 是疲惫时的小惊喜
一罐热饮下肚 心里也跟着暖和
不用等谁来疼爱 自己也能照顾自己
原来治愈 就是这样简单的选择

[Verse 2]
后来我常常 在深夜里犒劳自己
不一定是饮料 也可能是别的小惊喜
学会了在疲惫的时候 主动善待自己
这份小小的仪式感 让生活多了温度

[Pre-Chorus]
不需要多复杂的犒劳 简单就很好
生活的小确幸 藏在这些细微的瞬间

[Chorus]
深夜的自动贩卖机 是疲惫时的小惊喜
一罐热饮下肚 心里也跟着暖和
不用等谁来疼爱 自己也能照顾自己
原来治愈 就是这样简单的选择

[Bridge]
大厅的灯光温暖明亮 贩卖机静静地立着
谢谢这份小小的陪伴 温暖了加班的夜晚

[Outro]
喝完饮料走出大厅 夜风格外舒服
谢谢这台贩卖机 治愈了无数个疲惫的深夜""",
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
        "category": "sv_v4_zh_folk_pop_mix_07",
        "title": "StateVerge V4 ZH · folk/pop x heartbreak/healing · batch 8 (final)",
        "style": "StateVerge Music V4, Mandarin vocal, folk/pop mix, professional production",
        "prompt": variants[0]["prompt"],
        "no_vocals": False,
        "n_songs": 1,
        "wait_sec": 900,
        "target": 16,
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
