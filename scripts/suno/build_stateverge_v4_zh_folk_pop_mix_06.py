#!/usr/bin/env python3
"""Build StateVerge Music V4 ZH — folk/pop x heartbreak/healing mix, batch 6 of ~8."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_music_v4_zh_folk_pop_mix_catalog_06.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

TRACKS: list[tuple[str, str, str, str, str, str, list[str], str]] = [
    (
        "旧吉他断了一根弦",
        "broken_guitar_string",
        "房间角落",
        "folk",
        "heartbreak",
        "Chinese folk ballad, raw acoustic guitar with one deliberately thin string tone, "
        "hushed aching male vocals, sparse verses building into a fuller resolved chorus, "
        "BPM: 63, Key: E Minor",
        [
            "断了弦的吉他，弹不出完整的歌了。",
            "你教我的第一首歌，还没学完你就走了。",
            "修好它需要时间，就像修好这段心情一样。",
            "有些残缺，暂时不修补也没关系。",
            "吉他放在角落，等哪天有勇气再拿起来。",
            "谢谢那些和弦，曾经是我们最简单的快乐。",
        ],
        """[Intro]

[Verse 1]
房间角落的吉他 断了一根弦
是你教我弹的那把 还没学会全部的歌
你走了以后 我也没心情继续
它就这样安静地 靠在墙角旁边

[Pre-Chorus]
朋友说该修一修 我说再等等吧
好像修好了它 这段故事就真的结束了

[Chorus]
断弦的吉他 弹不出完整的旋律
就像我们的故事 也停在了那个夏天
不急着修补 就让它这样安静地放着
等哪天有勇气 再重新拨动琴弦

[Verse 2]
后来的某一天 我终于换上了新弦
手指有点生疏 却还记得你教的和弦
弹起那首没学完的歌 慢慢地补全了旋律
原来治愈自己 就是把没做完的事情做完

[Pre-Chorus]
朋友说该修一修 我说再等等吧
好像修好了它 这段故事就真的结束了

[Chorus]
断弦的吉他 弹不出完整的旋律
就像我们的故事 也停在了那个夏天
不急着修补 就让它这样安静地放着
等哪天有勇气 再重新拨动琴弦

[Bridge]
新的弦装上去 声音有点不一样
但那份曾经的快乐 我依然记得清楚

[Outro]
吉他重新响起 房间不再那么安静
谢谢那些和弦 陪我完成了这首未完的歌""",
    ),
    (
        "共同养的植物",
        "shared_plant_custody",
        "阳台一角",
        "folk",
        "heartbreak",
        "Chinese folk, gentle acoustic guitar with soft ambient texture, tender restrained female vocals, "
        "quiet unfolding pace with a warm, accepting final chorus, "
        "BPM: 69, Key: A Major",
        [
            "分手后留下的植物，是唯一没有争论的遗产。",
            "你走了，它却还在，继续陪着我生活。",
            "照顾它的时候，好像也在照顾曾经的自己。",
            "植物不懂离别，只知道认真生长。",
            "看着它开花，也算是这段感情最后的礼物。",
            "谢谢这盆植物，陪我度过了最难的那段日子。",
        ],
        """[Intro]

[Verse 1]
阳台上那盆植物 是我们一起买的
分开的时候 谁都没提起要带走它
它就这样留下来 安静地继续生长
好像不知道 我们已经不在一起

[Pre-Chorus]
浇水的时候 会想起你曾经的样子
但这份想念 渐渐变得平静而温柔

[Chorus]
共同养的植物 成了唯一的联系
它不懂离别 只知道认真地生长
我接过照顾它的责任 也接过了生活
原来治愈 是学会独自把日子过好

[Verse 2]
它开出了第一朵花 我拍照留作纪念
不是为了给谁看 只是想记录这份成长
就像我自己 也在这段时间里慢慢变好
一个人也能 把生活经营得完整

[Pre-Chorus]
浇水的时候 会想起你曾经的样子
但这份想念 渐渐变得平静而温柔

[Chorus]
共同养的植物 成了唯一的联系
它不懂离别 只知道认真地生长
我接过照顾它的责任 也接过了生活
原来治愈 是学会独自把日子过好

[Bridge]
阳光洒在叶子上 植物静静地生长
谢谢它陪我 度过了这段安静的时光

[Outro]
植物又长出新芽 阳台一片生机
谢谢这份意外的礼物 教会我如何好好生活""",
    ),
    (
        "手写的道歉信",
        "handwritten_apology",
        "抽屉深处",
        "folk",
        "heartbreak",
        "Chinese folk pop crossover, warm acoustic guitar with soft strings, "
        "aching sincere female vocals, restrained build into an emotional, wide chorus, "
        "BPM: 66, Key: D Minor",
        [
            "那封没有寄出的道歉信，藏着说不出口的遗憾。",
            "写了又撕，撕了又写，最后还是没有勇气。",
            "有些道歉，注定只能说给自己听。",
            "信纸泛黄了，遗憾却还很新鲜。",
            "原谅自己，也是这封信最后的意义。",
            "谢谢那次执笔，让我诚实地面对了自己的错。",
        ],
        """[Intro]

[Verse 1]
抽屉深处那封信 从来没有寄出去
写满了道歉的话 却没有勇气交给你
那时候太年轻 不懂得如何挽留
只能把遗憾 都写进这张信纸里

[Pre-Chorus]
一遍遍地修改 却始终没能寄出
原来说声对不起 比想象中更难开口

[Chorus]
手写的道歉信 装着未说的遗憾
这些年过去了 我依然没有忘记
不是为了你的原谅 是想诚实面对自己
原来这封信 最后是写给自己的救赎

[Verse 2]
如今我学会了 更坦诚地表达自己
不再让遗憾 堆积成说不出口的重量
这封信我留着 不是执念 是提醒
提醒自己 要勇敢地说出真心话

[Pre-Chorus]
一遍遍地修改 却始终没能寄出
原来说声对不起 比想象中更难开口

[Chorus]
手写的道歉信 装着未说的遗憾
这些年过去了 我依然没有忘记
不是为了你的原谅 是想诚实面对自己
原来这封信 最后是写给自己的救赎

[Bridge]
也许有一天 我会把它烧成灰烬
让这份遗憾 也化作释怀的风

[Outro]
信纸静静地躺在抽屉里 心情却渐渐平静
谢谢那次勇敢的执笔 教会我诚实面对遗憾""",
    ),
    (
        "巷子里的糖水铺",
        "alley_dessert_shop",
        "老巷糖水铺",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft marimba accent, cheerful conversational female vocals, "
        "easygoing everyday pace, sweet uplifting chorus, "
        "BPM: 84, Key: C Major",
        [
            "一碗糖水，是老巷子里最简单的幸福配方。",
            "老板娘的笑容，比糖水还要甜。",
            "慢下来喝一碗糖水，也是善待自己的方式。",
            "老巷子的烟火气，治愈了城市的匆忙。",
            "简单的甜，有时候比复杂的道理更管用。",
            "谢谢这家糖水铺，温暖了无数个平凡的傍晚。",
        ],
        """[Intro]

[Verse 1]
老巷子里的糖水铺 开了很多年
老板娘笑着招呼 还是那碗红豆沙
坐在小板凳上 慢慢地喝上一口
甜甜的滋味 把一天的疲惫都化开

[Pre-Chorus]
不需要多华丽的装饰 简单就很好
生活的幸福 有时候就是一碗糖水的甜

[Chorus]
巷子里的糖水铺 藏着最朴素的幸福
一碗甜汤下肚 心情也跟着变好
不用去很远的地方 寻找快乐的答案
它就藏在 这条老巷子的烟火气里

[Verse 2]
路过的人都会 停下来喝一碗
老板娘记得每个人的口味 像老朋友一样
这份简单的经营 撑起了整条巷子的温度
谢谢这样的地方 让忙碌的生活慢下来

[Pre-Chorus]
不需要多华丽的装饰 简单就很好
生活的幸福 有时候就是一碗糖水的甜

[Chorus]
巷子里的糖水铺 藏着最朴素的幸福
一碗甜汤下肚 心情也跟着变好
不用去很远的地方 寻找快乐的答案
它就藏在 这条老巷子的烟火气里

[Bridge]
夕阳照进巷子 糖水铺的灯亮起来
这份烟火气 是城市最温柔的角落

[Outro]
糖水喝完了 我笑着起身离开
谢谢这碗糖水 甜到了心里最深的地方""",
    ),
    (
        "楼梯间的猫粮碗",
        "stairwell_cat_bowl",
        "老楼楼梯间",
        "folk",
        "healing",
        "Chinese folk, light acoustic guitar with soft hand percussion, warm gentle male vocals, "
        "easygoing storytelling pace, small tender chorus lift, "
        "BPM: 76, Key: G Major",
        [
            "楼梯间的猫粮碗，是邻居之间无声的善意。",
            "不知道是谁在照顾流浪猫，却让整栋楼都温暖了。",
            "小小的善举，也能构成城市的温柔底色。",
            "陌生的邻里，因为一只猫有了共同的话题。",
            "善意不需要署名，做了就好。",
            "谢谢那些默默付出的人，让世界多了一点温柔。",
        ],
        """[Intro]

[Verse 1]
楼梯间角落 摆着一个猫粮碗
不知道是谁 每天悄悄地添满
流浪的橘猫 已经习惯了这里
楼里的邻居 也渐渐喜欢上它

[Pre-Chorus]
没有人认领这份善意 却一直在延续
原来陌生的邻里 也能这样默契

[Chorus]
楼梯间的猫粮碗 装着无声的温柔
不署名的善意 温暖了整栋楼
生活的美好 藏在这些小小的举动
谢谢那些 默默付出的陌生人

[Verse 2]
后来我也加入了 轮流喂猫的行列
邻居们因为这只猫 渐渐熟络起来
一只流浪猫 意外地拉近了大家的距离
这份温暖 是这栋楼最好的风景

[Pre-Chorus]
没有人认领这份善意 却一直在延续
原来陌生的邻里 也能这样默契

[Chorus]
楼梯间的猫粮碗 装着无声的温柔
不署名的善意 温暖了整栋楼
生活的美好 藏在这些小小的举动
谢谢那些 默默付出的陌生人

[Bridge]
猫咪蹭着腿边 满足地打着呼噜
这份简单的幸福 属于每一个善良的人

[Outro]
楼梯间的碗又添满了 阳光照进楼道
谢谢这份善意 让邻里之间多了温暖""",
    ),
    (
        "旧行李箱贴纸",
        "old_luggage_stickers",
        "储物间",
        "pop",
        "heartbreak",
        "Mandopop ballad, piano and soft strings with ambient texture, wistful reflective female vocals, "
        "slow nostalgic build into a cinematic, emotional chorus, "
        "BPM: 64, Key: A Minor",
        [
            "行李箱上的贴纸，是我们一起旅行的证据。",
            "每一张贴纸，都藏着一段共同的记忆。",
            "分开以后，箱子还留着，旅程却结束了。",
            "旧贴纸有点掉色，回忆却依然鲜明。",
            "我没有撕掉它们，就当是保留一份完整的曾经。",
            "谢谢那些旅行，让分开的我们都不曾后悔拥有过。",
        ],
        """[Intro]

[Verse 1]
储物间的旧行李箱 贴满了各地的贴纸
每一张 都是我们一起去过的地方
那时候满怀期待 计划着下一次旅行
如今行李箱还在 旅伴却已经不在身边

[Pre-Chorus]
朋友问要不要 撕掉这些旧贴纸
我说不用了 就让它们留在那里

[Chorus]
旧行李箱的贴纸 是我们的旅行地图
每一段路 都曾经那么真实地走过
不是舍不得忘记 是想完整地保留
那段陪伴 曾经真心地拥有过

[Verse 2]
后来我一个人 也开始了新的旅行
行李箱上 又贴上了新的地方
新旧贴纸叠在一起 像是人生的年轮
每一段旅程 都值得被认真记住

[Pre-Chorus]
朋友问要不要 撕掉这些旧贴纸
我说不用了 就让它们留在那里

[Chorus]
旧行李箱的贴纸 是我们的旅行地图
每一段路 都曾经那么真实地走过
不是舍不得忘记 是想完整地保留
那段陪伴 曾经真心地拥有过

[Bridge]
行李箱滚轮转动 载着新的故事出发
谢谢那些旧贴纸 陪我走过最初的旅程

[Outro]
行李箱收拾好了 我拉着它走向新的远方
谢谢那段旅行 教会我如何带着回忆前行""",
    ),
    (
        "冰箱贴留言",
        "fridge_magnet_note",
        "厨房冰箱",
        "pop",
        "heartbreak",
        "Mandopop, minimal piano with subtle synth pad, tender melancholic female vocals, "
        "sparse intimate verses opening into a warm, reflective chorus, "
        "BPM: 68, Key: F Major",
        [
            "冰箱上的留言磁贴，是我们曾经的日常。",
            "简单的字条，藏着两个人生活的痕迹。",
            "你走了以后，我没舍得擦掉那句话。",
            "小小的留言，是分开后最柔软的伤口。",
            "习惯性地看一眼冰箱，好像你还在。",
            "谢谢那些留言，记录过我们最真实的日子。",
        ],
        """[Intro]

[Verse 1]
厨房冰箱上 还贴着你的字条
写着晚点回来 记得留门这样的话
简单的几个字 是我们曾经的日常
如今我还留着它 舍不得擦掉

[Pre-Chorus]
每次打开冰箱 都会看见那行字
心里泛起一点点 说不清的酸楚

[Chorus]
冰箱贴的留言 是最柔软的痕迹
记录着我们 曾经真实的生活
不是不肯放下 是舍不得那份日常
原来最想念的 是这些琐碎的曾经

[Verse 2]
后来我也开始 在冰箱上写留言
只是写给自己 提醒今天要做的事
渐渐地 新的字条盖过了旧的
但那份曾经的温暖 从未真正消失

[Pre-Chorus]
每次打开冰箱 都会看见那行字
心里泛起一点点 说不清的酸楚

[Chorus]
冰箱贴的留言 是最柔软的痕迹
记录着我们 曾经真实的生活
不是不肯放下 是舍不得那份日常
原来最想念的 是这些琐碎的曾经

[Bridge]
也许有一天 我会换掉那张字条
但那份记忆 会一直留在心底

[Outro]
冰箱贴静静地贴着 厨房渐渐安静
谢谢那些留言 记录过我们最好的日常""",
    ),
    (
        "会员日的优惠券",
        "membership_day_coupon",
        "手机钱包",
        "pop",
        "heartbreak",
        "Mandopop, quirky synth pop with light beat, bittersweet playful female vocals, "
        "upbeat verses with an ironic twist into an emotional chorus, "
        "BPM: 96, Key: G Major",
        [
            "会员日的双人优惠券，现在只能一个人用了。",
            "曾经为了优惠专门等的日子，如今变得讽刺。",
            "生活的小细节，最容易戳中分手后的心酸。",
            "一个人也能把双人套餐吃完，这是种倔强。",
            "优惠券过期了，这段感情也是。",
            "谢谢那些约会，让平凡的优惠日也变得浪漫过。",
        ],
        """[Intro]

[Verse 1]
手机钱包弹出提醒 会员日的优惠券
是我们以前 每个月都会用的双人套餐
如今只剩我一个人 盯着这张优惠券发呆
用还是不用 忽然变成了一个难题

[Pre-Chorus]
朋友说就当犒劳自己 一个人也能吃两份
我笑着说好 心里却五味杂陈

[Chorus]
会员日的优惠券 见证过我们的约会
如今变成了 一个人的倔强庆祝
不是舍不得那份优惠 是舍不得那份陪伴
原来分手以后 连优惠券都带着回忆

[Verse 2]
后来我学会了 一个人享受这些优惠
不再需要凑对 也能把日子过得完整
生活的小确幸 不一定需要两个人分享
一个人也可以 把每一天过得精彩

[Pre-Chorus]
朋友说就当犒劳自己 一个人也能吃两份
我笑着说好 心里却五味杂陈

[Chorus]
会员日的优惠券 见证过我们的约会
如今变成了 一个人的倔强庆祝
不是舍不得那份优惠 是舍不得那份陪伴
原来分手以后 连优惠券都带着回忆

[Bridge]
优惠券用完了 我笑着走出餐厅
原来一个人 也能把生活过得热闹

[Outro]
手机钱包又空了一张券 生活继续向前
谢谢那些约会 曾经让平凡的日子发光""",
    ),
    (
        "深夜厨房的煎蛋",
        "midnight_fried_egg",
        "深夜厨房",
        "pop",
        "healing",
        "Mandopop, warm electric piano with soft groove, cozy relaxed female vocals, "
        "gentle late-night atmosphere, comforting uplifting chorus, "
        "BPM: 82, Key: D Major",
        [
            "深夜煎一个蛋，是对自己最简单的疼爱。",
            "不需要多丰盛，一份用心就足够治愈。",
            "认真对待每一餐，也是认真对待自己。",
            "厨房的灯光，是深夜里最温暖的存在。",
            "为自己做饭，是学会照顾自己的第一课。",
            "谢谢这份煎蛋，治愈了加班后的疲惫。",
        ],
        """[Intro]

[Verse 1]
深夜回到家 打开冰箱找点吃的
拿出两个鸡蛋 认真地煎一份晚餐
锅里滋滋作响 厨房飘着简单的香气
忙碌了一整天 这一刻终于慢了下来

[Pre-Chorus]
不需要多丰盛 简单也是一种疼爱
学会照顾自己 是长大最重要的一课

[Chorus]
深夜厨房的煎蛋 冒着小小的暖
犒劳这一天的辛苦 值得被好好对待
不用等谁做饭 自己也能照顾自己
原来治愈 就是这样简单的晚餐

[Verse 2]
后来我也爱上了 这份深夜的小仪式
不为别的 只想认真地对待每一餐
一个人的生活 也可以过得很精致
原来幸福 从来不需要盛大的排场

[Pre-Chorus]
不需要多丰盛 简单也是一种疼爱
学会照顾自己 是长大最重要的一课

[Chorus]
深夜厨房的煎蛋 冒着小小的暖
犒劳这一天的辛苦 值得被好好对待
不用等谁做饭 自己也能照顾自己
原来治愈 就是这样简单的晚餐

[Bridge]
煎蛋出锅的瞬间 心里满满的满足
原来爱自己 就是这些具体的瞬间

[Outro]
深夜的厨房渐渐安静 我吃完了这顿晚餐
谢谢自己 认真地疼爱了这一天的辛苦""",
    ),
    (
        "老照片修复软件",
        "old_photo_restoration",
        "手机相册",
        "pop",
        "healing",
        "Mandopop, warm acoustic guitar with soft strings, gentle sentimental female vocals, "
        "tender reflective pace with an uplifting nostalgic chorus, "
        "BPM: 74, Key: C Major",
        [
            "修复一张老照片，也是修复一段珍贵的记忆。",
            "泛黄的画面变得清晰，回忆也跟着鲜活起来。",
            "科技的温柔，是让美好的瞬间永不褪色。",
            "看着修复好的照片，感谢时间没有真的带走一切。",
            "有些记忆值得被认真对待，哪怕只是一张旧照片。",
            "谢谢这份修复，让爷爷奶奶的笑容重新清晰。",
        ],
        """[Intro]

[Verse 1]
翻出一张泛黄的老照片 是爷爷奶奶的合影
画面已经模糊 边角也有些破损
用软件慢慢修复 看着画面渐渐清晰
爷爷奶奶年轻的笑容 忽然又鲜活起来

[Pre-Chorus]
时间带走了很多 却带不走这份牵挂
科技的温柔 让美好重新被看见

[Chorus]
老照片修复完成 记忆也跟着清晰
那些珍贵的画面 值得被认真对待
不是执着于过去 是感恩曾经拥有
原来治愈 就是让美好永远清晰可见

[Verse 2]
把修复好的照片 洗出来送给爷爷奶奶
他们看着年轻时的自己 笑得像个孩子
这份小小的心意 是最好的礼物
原来爱 就是这样具体又温柔的举动

[Pre-Chorus]
时间带走了很多 却带不走这份牵挂
科技的温柔 让美好重新被看见

[Chorus]
老照片修复完成 记忆也跟着清晰
那些珍贵的画面 值得被认真对待
不是执着于过去 是感恩曾经拥有
原来治愈 就是让美好永远清晰可见

[Bridge]
照片摆上了新相框 家里多了一份温暖
谢谢这份修复 留住了最珍贵的笑容

[Outro]
老照片挂在墙上 阳光洒在上面
谢谢时间 也谢谢没有被遗忘的爱""",
    ),
    (
        "深夜听到的鸟叫",
        "midnight_bird_call",
        "凌晨窗边",
        "pop",
        "healing",
        "Mandopop, dreamy ambient synths with soft acoustic guitar, ethereal calming female vocals, "
        "spacious slow tempo, peaceful sunrise-feel chorus, "
        "BPM: 70, Key: A Major",
        [
            "凌晨听到第一声鸟叫，是黑夜结束的信号。",
            "熬过漫长的失眠夜，天总会亮。",
            "小小的声音，能带来巨大的安慰。",
            "自然的声音，永远是最好的治愈良药。",
            "原来黎明前的黑暗，也没有那么难熬。",
            "谢谢那声鸟叫，陪我熬过了最难的夜晚。",
        ],
        """[Intro]

[Verse 1]
凌晨的窗边 我还没有睡着
心里堆着说不清的烦恼 睡意迟迟不来
忽然听见一声鸟叫 划破了这片寂静
原来黑夜再长 也终究会迎来天亮

[Pre-Chorus]
那声鸟叫很轻 却像一句温柔的提醒
熬过去的夜 都会换来新的开始

[Chorus]
凌晨的鸟叫声 是黎明前的信号
提醒我黑夜再深 也终会过去
不用害怕失眠的夜 天总会亮起来
原来治愈 就藏在这样细微的声音里

[Verse 2]
后来我学着 在失眠的夜里聆听
风声鸟鸣 都是自然给的温柔陪伴
渐渐地不再那么害怕 独自面对黑夜
因为知道 黎明总会如期到来

[Pre-Chorus]
那声鸟叫很轻 却像一句温柔的提醒
熬过去的夜 都会换来新的开始

[Chorus]
凌晨的鸟叫声 是黎明前的信号
提醒我黑夜再深 也终会过去
不用害怕失眠的夜 天总会亮起来
原来治愈 就藏在这样细微的声音里

[Bridge]
天边泛起微光 鸟鸣渐渐多了起来
新的一天 带着希望悄悄降临

[Outro]
窗外渐渐亮起 我终于安心地睡去
谢谢那声鸟叫 陪我等到了天亮""",
    ),
    (
        "老井边的石桌",
        "old_well_stone_table",
        "村口老井",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft bamboo flute, gentle grounded male vocals, "
        "slow rural storytelling pace, tender uplifting chorus, "
        "BPM: 72, Key: D Major",
        [
            "老井边的石桌，坐着几代人的乘凉时光。",
            "夏夜的蒲扇和闲聊，是最朴素的幸福。",
            "慢下来的乡村时光，治愈着焦虑的心。",
            "老人的故事，是岁月沉淀下来的智慧。",
            "简单的陪伴，胜过千言万语的道理。",
            "谢谢那张石桌，留住了最温暖的乡愁。",
        ],
        """[Intro]

[Verse 1]
村口老井边 有一张旧石桌
夏天的傍晚 一家人围坐乘凉
奶奶摇着蒲扇 讲着从前的故事
星星一颗颗亮起 时间也慢慢变慢

[Pre-Chorus]
没有手机的年代 却觉得格外满足
简单的陪伴 是最踏实的幸福

[Chorus]
老井边的石桌 留住了乡村的夜晚
蒲扇摇啊摇 摇走一身的疲惫
慢下来的时光 治愈着忙碌的心
原来最好的生活 就是这样简单

[Verse 2]
如今很少 能有这样的夜晚
但每次回到老家 还是会想起石桌旁
奶奶的故事 依然那么温暖动人
这份乡愁 是刻在心里的温柔

[Pre-Chorus]
没有手机的年代 却觉得格外满足
简单的陪伴 是最踏实的幸福

[Chorus]
老井边的石桌 留住了乡村的夜晚
蒲扇摇啊摇 摇走一身的疲惫
慢下来的时光 治愈着忙碌的心
原来最好的生活 就是这样简单

[Bridge]
星空依然明亮 石桌依然安静
谢谢那段时光 教会我珍惜简单的陪伴

[Outro]
老井边的石桌还在 夜风轻轻吹过
谢谢这份乡愁 温暖了我漂泊的心""",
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
        "category": "sv_v4_zh_folk_pop_mix_05",
        "title": "StateVerge V4 ZH · folk/pop x heartbreak/healing · batch 6",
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
