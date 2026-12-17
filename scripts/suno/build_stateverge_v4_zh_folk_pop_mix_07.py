#!/usr/bin/env python3
"""Build StateVerge Music V4 ZH — folk/pop x heartbreak/healing mix, batch 7 of 8."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_music_v4_zh_folk_pop_mix_catalog_07.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

TRACKS: list[tuple[str, str, str, str, str, str, list[str], str]] = [
    (
        "共同存的定期",
        "joint_savings_account",
        "银行APP",
        "folk",
        "heartbreak",
        "Chinese folk ballad, restrained acoustic guitar with soft cello, "
        "quiet aching male vocals, patient build into a resigned but warm chorus, "
        "BPM: 65, Key: E Minor",
        [
            "共同存的定期，到期那天却只剩一个人去取。",
            "曾经计划的未来，变成了需要清算的过去。",
            "钱可以平分，那些计划却没法对半分。",
            "银行柜台前，签字的手有点颤抖。",
            "有些账户，注销的不只是数字。",
            "谢谢那些计划，曾经让未来看起来那么具体。",
        ],
        """[Intro]

[Verse 1]
银行APP弹出提醒 定期存款到期了
是我们那年 一起存下的小小计划
本来说好一起去旅行 用这笔钱
如今我一个人 站在柜台前面

[Pre-Chorus]
工作人员问 是否要继续存下去
我犹豫了一下 轻声说不用了

[Chorus]
共同存的定期 到期后归于平静
那些计划 也随之画上了句点
不是钱的事 是曾经那份憧憬
原来结束一段关系 连数字都带着心酸

[Verse 2]
后来我重新开了 属于自己的账户
存下每一笔钱 都是为了新的自己
不再需要谁的计划 也能好好生活
原来一个人 也能规划完整的未来

[Pre-Chorus]
工作人员问 是否要继续存下去
我犹豫了一下 轻声说不用了

[Chorus]
共同存的定期 到期后归于平静
那些计划 也随之画上了句点
不是钱的事 是曾经那份憧憬
原来结束一段关系 连数字都带着心酸

[Bridge]
新账户渐渐地 有了新的数字
那是我 给自己规划的新的远方

[Outro]
银行APP显示新的余额 我笑着关上手机
谢谢那些计划 曾经让我相信过未来""",
    ),
    (
        "老歌手的演唱会门票",
        "concert_ticket_old_singer",
        "抽屉里的票根",
        "folk",
        "heartbreak",
        "Chinese folk, warm acoustic guitar with soft string accompaniment, "
        "nostalgic bittersweet female vocals, gentle build into a cathartic chorus, "
        "BPM: 70, Key: G Major",
        [
            "那张演唱会门票，是我们唯一一起追星的证据。",
            "台上唱着情歌，台下我们也曾那么相信爱情。",
            "票根泛黄了，那晚的合唱却还很清晰。",
            "有些回忆，比感情本身活得更久。",
            "演唱会散场后，人群渐渐走散，我们也一样。",
            "谢谢那晚的歌声，陪我们度过了那么好的一晚。",
        ],
        """[Intro]

[Verse 1]
抽屉里那张票根 是那年的演唱会
我们跟着大合唱 唱得比谁都大声
台上的老歌手 唱着经典的情歌
那时候我们也以为 会一直这样幸福下去

[Pre-Chorus]
演唱会散场以后 人群渐渐地走散
就像我们的故事 也慢慢地淡了下来

[Chorus]
那张演唱会门票 还留着那晚的温度
歌声还在耳边 你却已经走远
不是遗憾那晚的合唱 是遗憾没能唱到最后
谢谢那些旋律 曾经那么真实地感动过我们

[Verse 2]
后来我又去看了 那位歌手的演唱会
一个人跟着唱 却唱出了不一样的心情
原来同一首歌 在不同的时候听
会有完全不同的 感受和意义

[Pre-Chorus]
演唱会散场以后 人群渐渐地走散
就像我们的故事 也慢慢地淡了下来

[Chorus]
那张演唱会门票 还留着那晚的温度
歌声还在耳边 你却已经走远
不是遗憾那晚的合唱 是遗憾没能唱到最后
谢谢那些旋律 曾经那么真实地感动过我们

[Bridge]
灯光渐渐暗下来 音乐还在继续
原来有些美好 只需要曾经拥有过

[Outro]
票根收进了纪念盒 演唱会的记忆还在
谢谢那晚的歌声 陪我们唱过最好的青春""",
    ),
    (
        "共同的存钱罐",
        "shared_piggy_bank",
        "书架上",
        "folk",
        "heartbreak",
        "Chinese folk pop crossover, gentle acoustic guitar with soft chime accents, "
        "tender wistful female vocals, slow unfolding pace with an accepting chorus, "
        "BPM: 68, Key: A Major",
        [
            "存钱罐里的硬币，是我们攒了很久的小梦想。",
            "打碎它的那天，梦想也跟着碎了一半。",
            "每一枚硬币，都是一次约定的见证。",
            "分开的时候，钱可以分，回忆却分不清楚。",
            "存钱罐空了，心里却装得更满了一些故事。",
            "谢谢那些约定，哪怕最后没能一起实现。",
        ],
        """[Intro]

[Verse 1]
书架上那个存钱罐 是我们一起买的
说好每天存一点 攒钱去想去的地方
硬币叮叮当当 落进去的声音很好听
那时候的梦想 装得满满当当

[Pre-Chorus]
分开的那天 我们把它打碎分钱
硬币散落一地 像是碎掉的曾经

[Chorus]
共同的存钱罐 装着未完成的梦想
如今打碎了 梦想也各自远走
不是钱的多少 是那份共同努力的心意
谢谢那些日子 我们曾那么认真地期待过

[Verse 2]
后来我又买了 一个新的存钱罐
一个人存钱 攒着属于自己的计划
不再需要凑数 也能实现小小的梦想
原来一个人 也能勇敢地往前走

[Pre-Chorus]
分开的那天 我们把它打碎分钱
硬币散落一地 像是碎掉的曾经

[Chorus]
共同的存钱罐 装着未完成的梦想
如今打碎了 梦想也各自远走
不是钱的多少 是那份共同努力的心意
谢谢那些日子 我们曾那么认真地期待过

[Bridge]
新的存钱罐渐渐地 又装满了硬币
这次的梦想 是我一个人也能实现的

[Outro]
存钱罐叮当作响 新的希望在生长
谢谢那段曾经 教会我如何认真存下期待""",
    ),
    (
        "菜市场的常客",
        "market_regular_customer",
        "清晨菜市场",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with light percussion, cheerful grounded female vocals, "
        "lively market atmosphere, warm everyday-life chorus, "
        "BPM: 88, Key: C Major",
        [
            "菜市场的摊主记得你的喜好，是最朴实的人情味。",
            "讨价还价里，藏着生活最真实的烟火气。",
            "买菜也可以是一种治愈，慢下来感受生活。",
            "认真挑选每一样食材，是对自己的用心。",
            "熟悉的摊位，是异乡里的一点点归属感。",
            "谢谢这个菜市场，让生活有了扎实的质感。",
        ],
        """[Intro]

[Verse 1]
清晨的菜市场 热闹又有烟火气
熟悉的摊主笑着 招呼老样子的青菜
讨价还价几句 摊主多送了一把葱
这份人情味 是城市里难得的温柔

[Pre-Chorus]
提着满满的菜篮子 心里格外踏实
生活的重量 原来可以这样具体又满足

[Chorus]
菜市场的常客 摊主记得我的喜好
简单的交流 藏着最朴素的温暖
认真买菜做饭 也是认真生活的样子
原来治愈 就藏在这样的烟火气里

[Verse 2]
后来我也认识了 好几个摊主朋友
他们会告诉我 什么菜最新鲜当季
这份熟悉的默契 让异乡也有了归属感
生活的美好 就藏在这些平凡的日常

[Pre-Chorus]
提着满满的菜篮子 心里格外踏实
生活的重量 原来可以这样具体又满足

[Chorus]
菜市场的常客 摊主记得我的喜好
简单的交流 藏着最朴素的温暖
认真买菜做饭 也是认真生活的样子
原来治愈 就藏在这样的烟火气里

[Bridge]
阳光洒满菜市场 人声鼎沸又温暖
这份烟火气 是生活最真实的模样

[Outro]
提着菜篮走出市场 心情格外舒畅
谢谢这份烟火气 治愈了平凡的清晨""",
    ),
    (
        "旧毛巾变成的抹布",
        "old_towel_to_rag",
        "厨房清洁",
        "folk",
        "healing",
        "Chinese folk, gentle acoustic guitar with soft wood-block percussion, warm easygoing male vocals, "
        "simple grounded pace, small satisfying chorus, "
        "BPM: 80, Key: D Major",
        [
            "旧毛巾变成抹布，是生活里最朴素的智慧。",
            "物尽其用，也是一种珍惜的态度。",
            "简单的循环利用，让生活更有质感。",
            "认真对待每一件小物，是热爱生活的体现。",
            "旧东西的新用途，藏着生活的巧思。",
            "谢谢这份朴素的智慧，教会我珍惜每一样东西。",
        ],
        """[Intro]

[Verse 1]
旧毛巾用久了 边角都磨得起了球
妈妈教我剪成小块 变成擦桌子的抹布
物尽其用的智慧 是她教给我的道理
生活不用浪费 每样东西都有它的价值

[Pre-Chorus]
简单的循环利用 藏着朴素的用心
原来节俭本身 也是一种生活的美学

[Chorus]
旧毛巾变成抹布 擦亮了平凡的日子
物尽其用的智慧 是最朴素的治愈
不用追求崭新 珍惜手边的一切
原来认真生活 就是这样具体的小事

[Verse 2]
如今我也学着 把旧物改造利用
旧衣服变成购物袋 旧瓶子种上绿植
这份巧思 让生活多了一份成就感
原来简单的智慧 也能带来满满的快乐

[Pre-Chorus]
简单的循环利用 藏着朴素的用心
原来节俭本身 也是一种生活的美学

[Chorus]
旧毛巾变成抹布 擦亮了平凡的日子
物尽其用的智慧 是最朴素的治愈
不用追求崭新 珍惜手边的一切
原来认真生活 就是这样具体的小事

[Bridge]
厨房被擦得锃亮 心里也格外舒畅
谢谢这份朴素的智慧 温柔了日常生活

[Outro]
抹布洗净晾在一旁 厨房焕然一新
谢谢妈妈教会的道理 珍惜才是最好的生活""",
    ),
    (
        "存了很久的话费",
        "long_saved_phone_credit",
        "手机账单",
        "pop",
        "heartbreak",
        "Mandopop, minimal piano with subtle electronic texture, quiet wistful female vocals, "
        "sparse verses building into a reflective, emotional chorus, "
        "BPM: 66, Key: D Minor",
        [
            "手机里存的通话时长，是留给你的最后一点习惯。",
            "曾经每天打电话，现在连号码都快记不清了。",
            "话费余额提醒，是最平凡的分手信号。",
            "那些没打完的电话，成了永远的遗憾。",
            "习惯性地想拨号，最后还是放下了手机。",
            "谢谢那些通话，曾经填满了我们的每一个夜晚。",
        ],
        """[Intro]

[Verse 1]
手机账单提醒 这个月的话费很低
不像以前 总是超额还要充值
那时候我们 每晚都要聊到很晚
现在手机安静 连号码都渐渐生疏

[Pre-Chorus]
偶尔想起要打给你 手指划过那个号码
最后还是放下 假装什么都没发生

[Chorus]
存了很久的话费 渐渐地用不完了
就像那些想说的话 也渐渐说不出口
不是没有话说 是没有资格再说
原来分开以后 连通话都成了奢侈

[Verse 2]
后来我把号码 悄悄地设成了免打扰
不是要忘记你 是想给自己一点空间
慢慢地适应 没有你消息的日子
生活还要继续 我也要好好向前走

[Pre-Chorus]
偶尔想起要打给你 手指划过那个号码
最后还是放下 假装什么都没发生

[Chorus]
存了很久的话费 渐渐地用不完了
就像那些想说的话 也渐渐说不出口
不是没有话说 是没有资格再说
原来分开以后 连通话都成了奢侈

[Bridge]
也许有一天 我们又能像朋友聊天
那时候的通话 会是轻松坦然的心情

[Outro]
手机屏幕暗了下来 夜色渐渐深了
谢谢那些通话 曾经温暖过无数个夜晚""",
    ),
    (
        "共享文档里的删除记录",
        "shared_doc_edit_history",
        "云文档",
        "pop",
        "heartbreak",
        "Mandopop, moody synths with subtle piano, restrained emotional female vocals, "
        "minimal modern verses building into a wide, cinematic chorus, "
        "BPM: 71, Key: F Minor",
        [
            "共享文档里的编辑记录，藏着我们计划的一切。",
            "旅行清单还没删，行程却已经取消了。",
            "看着修改记录，像在看一部关系的编年史。",
            "退出共享的那一刻，计划也彻底散场了。",
            "有些文档，最后只剩下遗憾的时间戳。",
            "谢谢那些计划，哪怕最后没能一起完成。",
        ],
        """[Intro]

[Verse 1]
云文档里那份旅行清单 还没有删除
密密麻麻的计划 是我们一起写下的期待
翻看编辑记录 能看到每一次的修改
那些细致的讨论 如今都变成了遗憾

[Pre-Chorus]
最后一次编辑 是我们吵架的那天
之后再也没有 任何新的更新

[Chorus]
共享文档里的记录 是关系的编年史
每一次修改 都曾经那么认真投入
如今退出共享 计划也随之搁浅
谢谢那些讨论 曾经那么真心地期待过

[Verse 2]
后来我把清单 保存成自己的备份
不是执着于计划本身 是舍不得那份用心
也许有一天 我会自己完成这趟旅行
带着曾经的期待 走向属于自己的远方

[Pre-Chorus]
最后一次编辑 是我们吵架的那天
之后再也没有 任何新的更新

[Chorus]
共享文档里的记录 是关系的编年史
每一次修改 都曾经那么认真投入
如今退出共享 计划也随之搁浅
谢谢那些讨论 曾经那么真心地期待过

[Bridge]
新建了一份文档 写着属于自己的计划
原来独自完成 也是一种圆满

[Outro]
云文档静静地存着 记录着那段过去
谢谢那些计划 教会我如何独自出发""",
    ),
    (
        "地铁失物招领处",
        "subway_lost_and_found",
        "地铁站",
        "pop",
        "heartbreak",
        "Mandopop, atmospheric piano with soft strings, tender melancholic female vocals, "
        "quiet opening building into a bittersweet, hopeful chorus, "
        "BPM: 69, Key: A Minor",
        [
            "去失物招领处找一条围巾，找到的却是遗失的自己。",
            "有些东西丢了还能找回，有些感情却不能。",
            "工作人员的耐心询问，意外地治愈了失落的心情。",
            "认领失物的过程，也是慢慢找回自己的过程。",
            "丢失和找回，是生活最真实的隐喻。",
            "谢谢那次寻找，让我明白有些东西值得努力找回。",
        ],
        """[Intro]

[Verse 1]
地铁失物招领处 我去寻找丢失的围巾
那是你送我的礼物 分开后也舍不得扔掉
工作人员耐心地帮我 翻找登记的物品
那份认真 意外地治愈了我低落的心情

[Pre-Chorus]
围巾终于找到了 我抱着它站在那里
忽然觉得 有些东西值得努力去找回

[Chorus]
失物招领处里 找回的不只是围巾
还有那份 差点弄丢的生活的勇气
有些东西丢了 还能耐心地寻找
就像自己 也值得被好好找回

[Verse 2]
围上找回的围巾 走出地铁站的瞬间
风有点凉 心里却是暖的
原来生活教会我们的 不只是失去
还有耐心寻找 和重新拥有的勇气

[Pre-Chorus]
围巾终于找到了 我抱着它站在那里
忽然觉得 有些东西值得努力去找回

[Chorus]
失物招领处里 找回的不只是围巾
还有那份 差点弄丢的生活的勇气
有些东西丢了 还能耐心地寻找
就像自己 也值得被好好找回

[Bridge]
围巾很暖 心里也渐渐地暖了起来
谢谢那次寻找 让我重新找回了自己

[Outro]
围着围巾走在路上 夕阳温柔地照着
谢谢那次失而复得 治愈了我的整个冬天""",
    ),
    (
        "深夜的自助洗衣店",
        "midnight_laundromat",
        "24小时洗衣店",
        "pop",
        "healing",
        "Mandopop, warm electric piano with gentle beat, soothing relaxed female vocals, "
        "quiet late-night groove, comforting reflective chorus, "
        "BPM: 78, Key: D Major",
        [
            "深夜的洗衣店，转动的滚筒也在治愈疲惫的心。",
            "看着衣服慢慢变干净，心情也跟着清爽起来。",
            "一个人做家务的深夜，也可以很安静很治愈。",
            "生活的琐碎，认真对待就是一种仪式。",
            "洗衣机的嗡嗡声，是深夜里奇妙的安心感。",
            "谢谢这家洗衣店，陪我洗净了一身的疲惫。",
        ],
        """[Intro]

[Verse 1]
深夜的自助洗衣店 只有我一个人
投币按下开始 滚筒开始转动
看着衣服在里面 一圈一圈地翻滚
今天的疲惫 好像也跟着被洗净

[Pre-Chorus]
坐在长椅上 静静地等待着
这份独处的时光 意外地治愈人心

[Chorus]
深夜的洗衣店 转动着安静的时光
把一身的疲惫 都交给这台机器
生活的琐碎 认真对待也很美好
原来治愈 就藏在这些平凡的时刻

[Verse 2]
衣服洗好烘干 叠得整整齐齐
提着干净的衣物 走在深夜的街道
心情格外轻松 像是完成了一件大事
生活的仪式感 就是这样具体地存在

[Pre-Chorus]
坐在长椅上 静静地等待着
这份独处的时光 意外地治愈人心

[Chorus]
深夜的洗衣店 转动着安静的时光
把一身的疲惫 都交给这台机器
生活的琐碎 认真对待也很美好
原来治愈 就藏在这些平凡的时刻

[Bridge]
洗衣店的灯还亮着 迎接下一个疲惫的人
这份安静的陪伴 是城市温柔的角落

[Outro]
提着干净衣物走回家 夜风格外舒服
谢谢这家洗衣店 治愈了忙碌的一天""",
    ),
    (
        "手机备忘录的心愿单",
        "phone_wishlist_note",
        "备忘录APP",
        "pop",
        "healing",
        "Mandopop, bright synth pads with acoustic guitar, hopeful uplifting female vocals, "
        "steady optimistic groove, joyful anthemic chorus, "
        "BPM: 92, Key: G Major",
        [
            "备忘录里的心愿单，是给未来自己的期许。",
            "划掉一个心愿的瞬间，是最有成就感的时刻。",
            "写下梦想的过程，本身就是一种治愈。",
            "小小的心愿，累积起来就是精彩的人生。",
            "认真对待自己的心愿，也是认真对待生活。",
            "谢谢这份清单，陪我一步步靠近想要的生活。",
        ],
        """[Intro]

[Verse 1]
备忘录里的心愿单 写满了小小的梦想
学一门新语言 去看一次日出
每完成一项 就认真地划掉它
这份成就感 比什么都让人满足

[Pre-Chorus]
不用等到万事俱备 现在就可以开始
生活的精彩 就藏在这些具体的行动里

[Chorus]
手机备忘录的心愿单 记录着成长的足迹
一个一个划掉 是给自己的鼓励
不用羡慕别人的精彩 认真完成自己的清单
原来幸福 就是这样一点点靠近

[Verse 2]
朋友看到我的清单 也开始写自己的心愿
我们互相鼓励 互相见证彼此的成长
生活因为这些小小的目标 变得更有意义
原来梦想 不需要多宏大才值得追求

[Pre-Chorus]
不用等到万事俱备 现在就可以开始
生活的精彩 就藏在这些具体的行动里

[Chorus]
手机备忘录的心愿单 记录着成长的足迹
一个一个划掉 是给自己的鼓励
不用羡慕别人的精彩 认真完成自己的清单
原来幸福 就是这样一点点靠近

[Bridge]
又划掉了一个心愿 心里满满的喜悦
原来追梦的路上 每一步都值得庆祝

[Outro]
心愿单又添了新的目标 未来充满期待
谢谢这份清单 陪我一步步成为更好的自己""",
    ),
    (
        "冬天的第一场雪",
        "first_snow_of_winter",
        "窗边",
        "pop",
        "healing",
        "Mandopop, dreamy synths with warm acoustic guitar, gentle joyful female vocals, "
        "wintry sparkling atmosphere, uplifting cozy chorus, "
        "BPM: 84, Key: A Major",
        [
            "第一场雪落下的瞬间，忽然觉得世界很温柔。",
            "小小的惊喜，能让平凡的一天变得特别。",
            "雪花飘落的声音，是冬天最安静的治愈。",
            "认真感受季节的变化，是热爱生活的方式。",
            "窗边看雪的时光，是给自己的小小仪式。",
            "谢谢这场雪，让冬天有了浪漫的理由。",
        ],
        """[Intro]

[Verse 1]
窗边忽然飘起雪花 是这个冬天的第一场
放下手中的事情 我静静地看着窗外
雪花轻轻落下 覆盖了整个城市
忽然觉得 平凡的日子也有了诗意

[Pre-Chorus]
不用去很远的地方 美好就在窗边
生活需要留心 才能发现这些惊喜

[Chorus]
冬天的第一场雪 是温柔的小惊喜
落在窗台上 也落进了忙碌的心里
认真感受季节 是热爱生活的方式
原来治愈 就是这样简单的瞬间

[Verse 2]
拍下这场初雪 发给远方的朋友
大家分享着 各自城市的冬天
这份简单的连接 让距离不再遥远
雪花飘落的声音 是冬天最美的音乐

[Pre-Chorus]
不用去很远的地方 美好就在窗边
生活需要留心 才能发现这些惊喜

[Chorus]
冬天的第一场雪 是温柔的小惊喜
落在窗台上 也落进了忙碌的心里
认真感受季节 是热爱生活的方式
原来治愈 就是这样简单的瞬间

[Bridge]
雪越下越大 整个世界都安静下来
这份纯白的温柔 是冬天给的礼物

[Outro]
雪还在下 窗边的灯光温暖明亮
谢谢这场初雪 治愈了平凡的一天""",
    ),
    (
        "老槐树下的乘凉椅",
        "old_locust_tree_chair",
        "村口大树",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft bamboo flute accent, gentle unhurried male vocals, "
        "rural storytelling pace, tender uplifting final chorus, "
        "BPM: 74, Key: G Major",
        [
            "老槐树下的乘凉椅，坐着一整个夏天的悠闲。",
            "树荫底下的风，比任何空调都更懂得温柔。",
            "慢下来的午后，是给自己最好的礼物。",
            "简单的发呆，也是认真生活的一部分。",
            "老树见证了很多人的成长，也治愈了很多人的疲惫。",
            "谢谢那棵老槐树，给了无数人一片安静的树荫。",
        ],
        """[Intro]

[Verse 1]
村口老槐树下 摆着一张竹椅
夏天的午后 我总爱坐在这里
树叶沙沙作响 挡住了刺眼的阳光
时间在这里 好像也变得格外温柔

[Pre-Chorus]
不用想工作的事 不用赶着去哪里
就这样坐着 让风吹散一身疲惫

[Chorus]
老槐树下的乘凉椅 接住了忙碌的心
坐一会儿 世界都变得安静
不需要做什么 只要好好地休息
原来治愈 就是这样简单的午后

[Verse 2]
村里的老人常在这里 摇着蒲扇聊天
孩子们在树下 追逐嬉戏笑声不断
这份简单的画面 是最踏实的幸福
原来生活的美好 从来不需要多复杂

[Pre-Chorus]
不用想工作的事 不用赶着去哪里
就这样坐着 让风吹散一身疲惫

[Chorus]
老槐树下的乘凉椅 接住了忙碌的心
坐一会儿 世界都变得安静
不需要做什么 只要好好地休息
原来治愈 就是这样简单的午后

[Bridge]
树叶飘落下来 落在竹椅上
这份安静的午后 值得被好好珍惜

[Outro]
老槐树下的风还在吹 竹椅静静地放着
谢谢这片树荫 治愈了无数个夏天的午后""",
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
        "category": "sv_v4_zh_folk_pop_mix_06",
        "title": "StateVerge V4 ZH · folk/pop x heartbreak/healing · batch 7",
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
