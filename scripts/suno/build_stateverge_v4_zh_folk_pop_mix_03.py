#!/usr/bin/env python3
"""Build StateVerge Music V4 ZH — folk/pop x heartbreak/healing mix, batch 3 of ~8-9."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_music_v4_zh_folk_pop_mix_catalog_03.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

TRACKS: list[tuple[str, str, str, str, str, str, list[str], str]] = [
    (
        "老照相馆",
        "old_photo_studio",
        "老照相馆",
        "folk",
        "heartbreak",
        "Chinese folk ballad, warm classical guitar with subtle music-box texture, "
        "soft nostalgic male vocals, slow unfolding structure into a fuller final chorus, "
        "BPM: 63, Key: F Major",
        [
            "那张合照，是我们唯一的证据。",
            "照相馆老板问要不要洗一张，我说好。",
            "定格的笑容，比后来的争吵更真实。",
            "相纸慢慢泛黄，回忆却还很鲜艳。",
            "有些幸福，只值得被拍下那一秒。",
            "我把照片收好，也把那段日子收好。",
        ],
        """[Intro]

[Verse 1]
老照相馆的灯光 还是那样昏黄
我们靠得很近 笑得有点紧张
快门按下的瞬间 定格了那年
后来的故事 都没有那天简单

[Pre-Chorus]
相纸洗出来的时候 你已经不在身旁
我一个人去取 假装若无其事的模样

[Chorus]
老照相馆里 还挂着别人的笑脸
我们的那张 被我锁进了抽屉里面
不是舍不得看 是怕看了会想念
原来幸福定格的瞬间 最经不起回看

[Verse 2]
后来经过那条街 我绕道走过去
不是害怕想起 是怕想起后难过太久
照相馆的老板 应该早就忘了我们
可我还记得 那天你穿的那件衣服

[Pre-Chorus]
相纸洗出来的时候 你已经不在身旁
我一个人去取 假装若无其事的模样

[Chorus]
老照相馆里 还挂着别人的笑脸
我们的那张 被我锁进了抽屉里面
不是舍不得看 是怕看了会想念
原来幸福定格的瞬间 最经不起回看

[Bridge]
如果有一天 我能笑着拿出那张照片
大概就是 我真正放下的那一天

[Outro]
老照相馆的灯 还是那样昏黄
谢谢那张照片 留住了我们最好的模样""",
    ),
    (
        "单车后座",
        "bike_back_seat",
        "老街单车",
        "folk",
        "heartbreak",
        "Chinese folk, bright fingerstyle guitar with light shaker percussion, "
        "warm but bittersweet female vocals, gentle forward momentum throughout, "
        "BPM: 82, Key: D Major",
        [
            "你的单车后座，是我坐过最安心的位置。",
            "风从耳边吹过，那是最简单的快乐。",
            "后来单车换了，后座却再也没坐过别人。",
            "那条老街，还记得我们骑过的样子。",
            "单纯的喜欢，最经不起长大。",
            "谢谢那段路，让我知道被珍惜的感觉。",
        ],
        """[Intro]

[Verse 1]
你的单车后座 是我最喜欢的位置
风从耳边吹过 我抱着你的腰
老街的梧桐树 一棵一棵地退后
那时候觉得 这样就是全世界

[Pre-Chorus]
后来我们都长大了 各自往前走
单车还留在记忆里 停在那条老街

[Chorus]
单车后座的风 还记得那年夏天
你载着我 骑过整条热闹的街
简单的快乐 后来很难再找到
原来最好的时光 就是那么简单纯粹

[Verse 2]
偶尔路过那条街 还会想起那阵风
不是遗憾没有继续 是感谢曾经拥有
你教会我的快乐 很单纯很干净
就像那年夏天 一直吹着的风

[Pre-Chorus]
后来我们都长大了 各自往前走
单车还留在记忆里 停在那条老街

[Chorus]
单车后座的风 还记得那年夏天
你载着我 骑过整条热闹的街
简单的快乐 后来很难再找到
原来最好的时光 就是那么简单纯粹

[Bridge]
如果时间可以倒退 我还是会坐上你的后座
因为那阵风 是我最想留住的青春

[Outro]
单车后座空了 风还在吹
谢谢那年夏天 载着我快乐地飞""",
    ),
    (
        "借书证",
        "library_card",
        "老图书馆",
        "folk",
        "heartbreak",
        "Chinese folk pop crossover, gentle acoustic guitar with soft piano underlay, "
        "quiet introspective female vocals, understated buildup to a warm chorus, "
        "BPM: 68, Key: E Minor",
        [
            "借书证上的名字，是我们唯一的合照替代品。",
            "你写的批注，我一遍遍地重读。",
            "还书的那天，也把一段故事还了回去。",
            "图书馆很安静，安静得能听见想念。",
            "有些喜欢，写在书页的空白处。",
            "那本书我没有还，就当是留个纪念。",
        ],
        """[Intro]

[Verse 1]
借书证上的名字 还是你帮我写的
图书馆的角落 是我们常坐的地方
你在书页边 写下小小的批注
我一页一页地读 也一页一页地想

[Pre-Chorus]
后来你转学了 借书证还留在我这里
每次路过图书馆 都会想起那段安静的时光

[Chorus]
借书证还在钱包里 名字已经模糊
那些批注的字迹 却依然清晰
原来最深的喜欢 藏在这些细节里面
不说出口 也一样温柔

[Verse 2]
图书馆翻新了 换了新的桌椅
只有那扇窗 还是我们坐过的位置
我借了很多新书 却没再遇到那样的批注
原来有些默契 只属于那段时光

[Pre-Chorus]
后来你转学了 借书证还留在我这里
每次路过图书馆 都会想起那段安静的时光

[Chorus]
借书证还在钱包里 名字已经模糊
那些批注的字迹 却依然清晰
原来最深的喜欢 藏在这些细节里面
不说出口 也一样温柔

[Bridge]
如果有一天 我们又在书店重逢
希望那时候 我们都能笑着打招呼

[Outro]
借书证静静地躺着 图书馆依然安静
谢谢那些批注 陪我读完了那段青春""",
    ),
    (
        "奶奶的针线盒",
        "grandmas_sewing_box",
        "老房子",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft erhu accent, gentle storytelling female vocals, "
        "unhurried tempo with tender dynamic swell in chorus, "
        "BPM: 70, Key: G Major",
        [
            "针线盒里装着的，是奶奶一辈子的耐心。",
            "缝补的不只是衣服，还有生活的裂缝。",
            "小时候不懂，长大后才明白那份认真。",
            "一针一线，都是说不出口的爱。",
            "奶奶的手很粗糙，缝出来的针脚却很温柔。",
            "有些传承，藏在一个旧盒子里。",
        ],
        """[Intro]

[Verse 1]
老房子的抽屉里 那个针线盒还在
奶奶坐在窗边 一针一线地缝补
小时候不懂事 觉得那样很慢
长大后才明白 那是最耐心的爱

[Pre-Chorus]
她从不说想念 也不说辛苦
只是把日子 一针一线地缝得完整

[Chorus]
奶奶的针线盒 装着旧时光
一针一线 缝好了生活的破洞
她教会我的 不只是缝补的手艺
是遇到裂缝时 也要耐心面对

[Verse 2]
如今我也学着 拿起针线盒
笨拙地缝着 却想起奶奶的样子
她已经不在了 针线盒还留着
每次打开它 都像回到那个午后

[Pre-Chorus]
她从不说想念 也不说辛苦
只是把日子 一针一线地缝得完整

[Chorus]
奶奶的针线盒 装着旧时光
一针一线 缝好了生活的破洞
她教会我的 不只是缝补的手艺
是遇到裂缝时 也要耐心面对

[Bridge]
窗边的阳光 还是那样温暖
谢谢那些针脚 缝住了我们的从前

[Outro]
针线盒静静地放着 阳光洒在上面
谢谢奶奶 教会我耐心地生活""",
    ),
    (
        "邻居的问候",
        "neighbors_greeting",
        "楼道口",
        "folk",
        "healing",
        "Chinese folk, light acoustic guitar with soft hand percussion, warm easygoing male vocals, "
        "conversational pace, small comforting lift into chorus, "
        "BPM: 80, Key: C Major",
        [
            "楼道里一句「吃了吗」，是最朴素的关心。",
            "陌生人变成邻居，是因为这些日常的问候。",
            "不用深交，一句问候也是被记挂的证明。",
            "生活的温暖，常常藏在这些不起眼的瞬间。",
            "认真回应每一句问候，也是一种善意的传递。",
            "谢谢那些让楼道变得温暖的邻居。",
        ],
        """[Intro]

[Verse 1]
楼道口遇见邻居 她笑着问我吃了吗
简单的一句话 却让心里暖了一下
搬来这里不久 还不太熟悉这个城市
这句问候 却让陌生变得亲切

[Pre-Chorus]
不需要多深的交情 一句关心就足够
生活的温暖 常常藏在这些小事里面

[Chorus]
楼道里的问候 简单又踏实
一句吃了吗 治好了漂泊的心
原来陌生的城市 也能有这样的温柔
让每一次回家 都多了一点期待

[Verse 2]
后来我也学着 主动打招呼问候
渐渐地 楼道不再只是经过的地方
邻居们互相记挂 分享着彼此的生活
这份简单的善意 是最好的城市礼物

[Pre-Chorus]
不需要多深的交情 一句关心就足够
生活的温暖 常常藏在这些小事里面

[Chorus]
楼道里的问候 简单又踏实
一句吃了吗 治好了漂泊的心
原来陌生的城市 也能有这样的温柔
让每一次回家 都多了一点期待

[Bridge]
楼道的灯亮起来 脚步声渐渐熟悉
原来家的感觉 就是这样慢慢筑起

[Outro]
楼道口又传来问候 我笑着回应
谢谢这份温暖 让异乡也有了归属""",
    ),
    (
        "老树下的石凳",
        "stone_bench_under_tree",
        "小区花园",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft flute accent, calm reflective male vocals, "
        "slow contemplative pace with gentle lift in the chorus, "
        "BPM: 66, Key: D Major",
        [
            "老树下的石凳，坐着的是慢下来的时光。",
            "什么都不做，看看树叶也是一种休息。",
            "生活太快，需要一张石凳让自己停下。",
            "树荫底下的风，比空调更懂得温柔。",
            "偶尔的发呆，也是认真生活的一部分。",
            "谢谢这张石凳，接住了我所有的疲惫。",
        ],
        """[Intro]

[Verse 1]
小区花园的老树下 有一张石凳
下班路过 我总会坐一会儿
树叶沙沙作响 像是在说慢一点
今天的烦恼 好像也没那么重了

[Pre-Chorus]
不用看手机 不用想明天的事
就这样坐着 让风吹散一身的疲惫

[Chorus]
老树下的石凳 接住了我的疲惫
坐一会儿 心情也慢慢地变好
不需要去哪里 只要好好停一停
原来休息 就是这样简单的事情

[Verse 2]
后来我常来 这张熟悉的石凳
有时候带本书 有时候只是发呆
邻居阿姨也会 坐在旁边聊聊天
这份简单的陪伴 治愈了忙碌的一天

[Pre-Chorus]
不用看手机 不用想明天的事
就这样坐着 让风吹散一身的疲惫

[Chorus]
老树下的石凳 接住了我的疲惫
坐一会儿 心情也慢慢地变好
不需要去哪里 只要好好停一停
原来休息 就是这样简单的事情

[Bridge]
树叶飘落下来 落在石凳上
时间慢下来的时候 心也跟着安静下来

[Outro]
老树下的石凳还在 风轻轻地吹过
谢谢这片树荫 陪我度过了很多个傍晚""",
    ),
    (
        "情歌歌词",
        "love_song_lyrics",
        "耳机里的歌",
        "pop",
        "heartbreak",
        "Mandopop ballad, piano-led with subtle strings, emotionally raw female vocals, "
        "restrained verses building into a powerful, wide chorus, "
        "BPM: 69, Key: A Minor",
        [
            "以前不懂的情歌，分手后忽然全都听懂了。",
            "原来每一句歌词，都是别人替我说的心事。",
            "循环播放的不是歌，是不愿放下的自己。",
            "耳机里的旋律，藏着说不出口的眼泪。",
            "音乐比我诚实，它替我承认了想念。",
            "谢谢这些歌，陪我把情绪唱完。",
        ],
        """[Intro]

[Verse 1]
耳机里放着 一首以前跳过的情歌
歌词写着思念 我却从没认真听过
分手以后 忽然每一句都懂了
原来这些旋律 早就写好了我的心事

[Pre-Chorus]
我循环播放着 一遍又一遍
不是喜欢这首歌 是舍不得这份感觉

[Chorus]
情歌的歌词 写着我说不出的话
每一个音符 都替我流了泪
原来音乐比我 更懂得诚实
把想念唱出来 好像也没那么难了

[Verse 2]
朋友说别再听了 会一直沉浸在过去
可是这首歌 是我唯一敢哭的地方
戴上耳机的瞬间 世界安静了下来
只剩旋律陪着我 慢慢消化这场心碎

[Pre-Chorus]
我循环播放着 一遍又一遍
不是喜欢这首歌 是舍不得这份感觉

[Chorus]
情歌的歌词 写着我说不出的话
每一个音符 都替我流了泪
原来音乐比我 更懂得诚实
把想念唱出来 好像也没那么难了

[Bridge]
也许有一天 这首歌只是一首歌
不再让我 想起那些没说完的话

[Outro]
耳机里的歌 渐渐放到了尾声
谢谢这首歌 陪我把心事唱完""",
    ),
    (
        "双人房清空一半",
        "half_empty_room",
        "空出来的柜子",
        "pop",
        "heartbreak",
        "Mandopop, moody piano with subtle electronic textures, controlled emotional female vocals, "
        "sparse verses opening into a cinematic, reverb-heavy chorus, "
        "BPM: 64, Key: D Minor",
        [
            "衣柜空出一半，是分手最具体的证据。",
            "少了一半的空间，却觉得整个房间都空了。",
            "习惯占据的位置，突然变得多余。",
            "重新填满衣柜，也是重新填满生活的开始。",
            "空出来的地方，慢慢会有新的故事。",
            "谢谢那段日子，也谢谢现在重新开始的勇气。",
        ],
        """[Intro]

[Verse 1]
衣柜清空了一半 你的东西都搬走了
剩下的空间 忽然显得那么陌生
我站在房间中央 不知道该做什么
原来一个人的空间 也可以这样安静

[Pre-Chorus]
朋友问要不要 帮我把空间填满
我说不急 先学会习惯这份空

[Chorus]
双人房清空一半 心里也空了一块
但空出来的地方 也是重新开始的机会
不急着填满 慢慢地整理自己
原来一个人 也能把生活过得完整

[Verse 2]
后来我买了新的书架 摆上喜欢的东西
空出来的地方 渐渐有了新的样子
不是要忘记 曾经两个人的日子
是学会了 一个人也能好好生活

[Pre-Chorus]
朋友问要不要 帮我把空间填满
我说不急 先学会习惯这份空

[Chorus]
双人房清空一半 心里也空了一块
但空出来的地方 也是重新开始的机会
不急着填满 慢慢地整理自己
原来一个人 也能把生活过得完整

[Bridge]
房间渐渐地 有了新的温度
原来空出来的地方 是留给更好的自己

[Outro]
房间不再那么空 我笑着环顾四周
谢谢这段时间 教会我重新开始""",
    ),
    (
        "纪念日提醒",
        "anniversary_reminder",
        "手机日历",
        "pop",
        "heartbreak",
        "Mandopop, minimal piano and soft strings, delicate emotional female vocals, "
        "quiet opening building into a soaring, cinematic chorus, "
        "BPM: 62, Key: F Minor",
        [
            "手机弹出纪念日提醒，才想起该删掉这个日期。",
            "系统不知道我们已经结束了，还在提醒我记得。",
            "删掉提醒的那一刻，好像又告别了一次。",
            "有些日期，需要时间才能真正翻篇。",
            "曾经期待的提醒，现在变成了心酸的提示。",
            "删掉它，是我给自己的一个交代。",
        ],
        """[Intro]

[Verse 1]
手机忽然弹出提醒 今天是我们的纪念日
可是我们 早就已经没有了以后
系统还记得这个日期 却不知道我们已经结束
我盯着屏幕 一时间不知道该怎么办

[Pre-Chorus]
手指悬在删除键上 犹豫了很久很久
原来结束一段关系 连删除都需要勇气

[Chorus]
纪念日的提醒 还在屏幕上亮着
我终于按下删除 也删掉了这份执着
不是要忘记曾经 是要学会往前走
原来告别 需要这样具体的一步

[Verse 2]
删掉以后的日历 忽然变得干净
没有了那个日期 提醒着我曾经受过的伤
慢慢地填上新的安排 新的期待
生活总要 继续往前走下去

[Pre-Chorus]
手指悬在删除键上 犹豫了很久很久
原来结束一段关系 连删除都需要勇气

[Chorus]
纪念日的提醒 还在屏幕上亮着
我终于按下删除 也删掉了这份执着
不是要忘记曾经 是要学会往前走
原来告别 需要这样具体的一步

[Bridge]
也许明年的今天 我已经不会再想起
那时候的自己 应该已经真正放下

[Outro]
日历翻到了新的一页 心情也渐渐晴朗
谢谢这个提醒 陪我完成了最后的告别""",
    ),
    (
        "播放列表随机播放",
        "shuffle_playlist",
        "通勤路上",
        "pop",
        "healing",
        "Mandopop, warm synth pads with light acoustic guitar, bright easygoing female vocals, "
        "upbeat but relaxed groove, feel-good nostalgic lift, "
        "BPM: 100, Key: G Major",
        [
            "随机播放跳出的老歌，是意外的小确幸。",
            "熟悉的旋律响起，一整天的心情都变好了。",
            "生活的惊喜，有时候就是这么简单。",
            "老歌像老朋友，总在恰好的时候出现。",
            "通勤路上的音乐，是治愈疲惫的良药。",
            "谢谢那首歌，让平凡的一天有了色彩。",
        ],
        """[Intro]

[Verse 1]
公交车上戴上耳机 按下随机播放
忽然跳出一首 好久没听的老歌
熟悉的前奏响起 心情瞬间明亮
原来惊喜 就藏在这样的小事里面

[Pre-Chorus]
拥挤的车厢里 我偷偷跟着哼唱
这首歌好像知道 我今天需要一点快乐

[Chorus]
随机播放的老歌 是意外的小确幸
熟悉的旋律 治好了通勤的疲惫
生活不需要 太多刻意的安排
惊喜自己会来 只要好好留心期待

[Verse 2]
后来我常常 期待随机播放的惊喜
不知道下一首会是什么 却觉得很有意思
原来快乐可以这么简单 一首歌就够了
不用追求太多 珍惜眼前的小确幸

[Pre-Chorus]
拥挤的车厢里 我偷偷跟着哼唱
这首歌好像知道 我今天需要一点快乐

[Chorus]
随机播放的老歌 是意外的小确幸
熟悉的旋律 治好了通勤的疲惫
生活不需要 太多刻意的安排
惊喜自己会来 只要好好留心期待

[Bridge]
公交车到站了 我摘下耳机起身
带着这份好心情 走向今天的忙碌

[Outro]
播放列表还在继续 下一首会是什么呢
谢谢音乐 总在恰好的时候给我惊喜""",
    ),
    (
        "便利店关东煮",
        "convenience_store_oden",
        "深夜便利店",
        "pop",
        "healing",
        "Mandopop, warm electric piano with light beat, cozy relaxed vocals, "
        "gentle late-night groove, small-comfort atmosphere, "
        "BPM: 84, Key: C Major",
        [
            "深夜的关东煮，是加班后最简单的安慰。",
            "热气腾腾的一份，暖的不只是胃。",
            "便利店的灯光，是深夜里最温柔的存在。",
            "一个人吃饭，也可以吃得很满足。",
            "小小的犒劳，是对自己努力的肯定。",
            "谢谢这份关东煮，陪我走完加班的夜晚。",
        ],
        """[Intro]

[Verse 1]
加完班走出公司 已经是深夜时分
路过便利店的灯光 忽然觉得很温暖
点一份关东煮 萝卜和玉米都要
热气模糊了玻璃 也模糊了一天的疲惫

[Pre-Chorus]
一个人站在店里 慢慢地吃着
这份简单的满足 是今天最好的礼物

[Chorus]
深夜的关东煮 冒着小小的暖
犒劳今天努力的自己 值得被好好对待
不需要多丰盛 简单也很满足
原来治愈 就是这样具体的幸福

[Verse 2]
便利店的员工 对我笑着道谢光临
这份平常的礼貌 也让深夜多了点温度
吃完这碗关东煮 心里踏实了不少
明天又是新的一天 我已经准备好了

[Pre-Chorus]
一个人站在店里 慢慢地吃着
这份简单的满足 是今天最好的礼物

[Chorus]
深夜的关东煮 冒着小小的暖
犒劳今天努力的自己 值得被好好对待
不需要多丰盛 简单也很满足
原来治愈 就是这样具体的幸福

[Bridge]
走出便利店 夜风有点凉
但心里却是 暖暖的满足感

[Outro]
便利店的灯还亮着 我转身走向回家的路
谢谢这份关东煮 温暖了今天最后的时光""",
    ),
    (
        "写给未来的信",
        "letter_to_future_self",
        "书桌前",
        "pop",
        "healing",
        "Mandopop, warm acoustic guitar with soft strings, sincere hopeful female vocals, "
        "gentle build from intimate verse to an uplifting, hopeful chorus, "
        "BPM: 76, Key: D Major",
        [
            "写给未来的信，是给现在的自己一份鼓励。",
            "不知道未来会怎样，但今天很认真地活着。",
            "把心事写下来，好像也没那么沉重了。",
            "对未来的自己说声辛苦了，也是一种爱自己的方式。",
            "希望未来的我，还记得今天的这份勇敢。",
            "谢谢现在的自己，认真地写下了这封信。",
        ],
        """[Intro]

[Verse 1]
书桌前铺开信纸 认真地写下今天
不知道未来的你 会不会还记得此刻
最近过得不容易 但还是努力撑着
想告诉未来的自己 我一直没有放弃

[Pre-Chorus]
把心事都写进信里 封好放进抽屉
等有一天打开 会是怎样的心情

[Chorus]
写给未来的信 装着今天的勇敢
不知道那时候的你 过得好不好
希望你还记得 曾经这样努力过
也希望你比现在 更加从容坦然

[Verse 2]
也许多年以后 我会翻出这封信
读到今天的心情 会心一笑或红了眼眶
无论那时候如何 都要谢谢现在的自己
认真地活着 认真地写下这一切

[Pre-Chorus]
把心事都写进信里 封好放进抽屉
等有一天打开 会是怎样的心情

[Chorus]
写给未来的信 装着今天的勇敢
不知道那时候的你 过得好不好
希望你还记得 曾经这样努力过
也希望你比现在 更加从容坦然

[Bridge]
信纸封好的瞬间 心里忽然很平静
原来给自己的期许 就是最好的礼物

[Outro]
信封收好放进抽屉 书桌前渐渐安静
谢谢现在的自己 写下了这份温柔的期待""",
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
        "category": "sv_v4_zh_folk_pop_mix_02",
        "title": "StateVerge V4 ZH · folk/pop x heartbreak/healing · batch 3",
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
