#!/usr/bin/env python3
"""Build StateVerge Music V4 ZH — folk/pop x heartbreak/healing mix, batch 5 of ~8-9."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_music_v4_zh_folk_pop_mix_catalog_05.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

TRACKS: list[tuple[str, str, str, str, str, str, list[str], str]] = [
    (
        "老院子的秋千",
        "old_yard_swing",
        "老家院子",
        "folk",
        "heartbreak",
        "Chinese folk ballad, warm classical guitar with soft wind-chime texture, "
        "gentle nostalgic female vocals, unhurried pace with a wistful chorus lift, "
        "BPM: 67, Key: A Major",
        [
            "秋千还在晃，坐上去的人却换了。",
            "你推着我的那双手，后来再没牵过。",
            "老院子的夏天，是我们最干净的时光。",
            "长大后才明白，有些人只能陪你到某个季节。",
            "秋千吱呀作响，像是在替我们叹息。",
            "谢谢那些夏天，教会我什么是纯粹的喜欢。",
        ],
        """[Intro]

[Verse 1]
老院子里的秋千 还挂在那棵树上
你曾经推着我 笑声传遍整个夏天
后来你搬去了远方 我们渐渐没了联系
秋千还在晃 却只剩我一个人的重量

[Pre-Chorus]
风吹过院子 带来熟悉的蝉鸣
只是身边 少了那个陪我笑的人

[Chorus]
老院子的秋千 记得那年夏天
你推着我 飞向蓝天的方向
后来的故事 我们各自书写
谢谢那阵风 曾经那么简单地快乐过

[Verse 2]
如今我也长大了 偶尔回到老院子
秋千还在 只是已经生了锈
坐上去轻轻摇晃 好像又听见你的笑声
原来最好的时光 一直留在这里

[Pre-Chorus]
风吹过院子 带来熟悉的蝉鸣
只是身边 少了那个陪我笑的人

[Chorus]
老院子的秋千 记得那年夏天
你推着我 飞向蓝天的方向
后来的故事 我们各自书写
谢谢那阵风 曾经那么简单地快乐过

[Bridge]
如果有一天 你也回到这个院子
希望我们还能 像那年一样笑着打招呼

[Outro]
秋千轻轻摇晃 夕阳洒满院子
谢谢那年夏天 陪我度过最纯粹的时光""",
    ),
    (
        "老式座机",
        "old_landline_phone",
        "客厅角落",
        "folk",
        "heartbreak",
        "Chinese folk, sparse acoustic guitar with soft bell-tone accent, "
        "quiet restrained male vocals, patient build into a warm final chorus, "
        "BPM: 64, Key: E Minor",
        [
            "老式座机很少响了，就像你很少想起我。",
            "记熟的号码，后来成了不敢拨的数字。",
            "座机的铃声，是那个年代最踏实的期待。",
            "长途电话费很贵，思念却从不打折。",
            "挂断电话前的沉默，比对话更让人难忘。",
            "谢谢那些通话，陪我们走过分隔两地的日子。",
        ],
        """[Intro]

[Verse 1]
客厅角落的座机 很少再响起
你的号码我还记得 却不敢轻易拨打
那时候我们靠着 一根电话线维系
长途费很贵 思念却总说不完

[Pre-Chorus]
挂断电话之前 总有几秒的沉默
好像谁先说再见 就先输掉了想念

[Chorus]
老式座机安静着 号码还记在心里
那些年的长途电话 是我们最珍贵的联系
后来渐渐地 我们都没再拨打
原来距离最后 输给的是时间

[Verse 2]
如今人人都有手机 座机渐渐被淘汰
可我还留着它 舍不得把它换掉
它记得那些 我们熬夜聊天的晚上
也记得后来 慢慢变淡的联系

[Pre-Chorus]
挂断电话之前 总有几秒的沉默
好像谁先说再见 就先输掉了想念

[Chorus]
老式座机安静着 号码还记在心里
那些年的长途电话 是我们最珍贵的联系
后来渐渐地 我们都没再拨打
原来距离最后 输给的是时间

[Bridge]
如果有一天 它忽然又响起
我大概还是会 认出那个号码

[Outro]
老式座机静静地放着 客厅很安静
谢谢那些通话 曾经拉近过我们的距离""",
    ),
    (
        "淋湿的校服",
        "wet_school_uniform",
        "校门口",
        "folk",
        "heartbreak",
        "Chinese folk pop crossover, bright acoustic guitar with light rain-stick texture, "
        "youthful bittersweet female vocals, gentle build into an emotional chorus, "
        "BPM: 74, Key: D Major",
        [
            "那件被淋湿的校服，是青春最鲜明的记号。",
            "你把外套披在我身上，那是最直接的喜欢。",
            "青涩的告白，藏在一件湿透的衣服里。",
            "毕业以后，我们连道别都没来得及好好说。",
            "校门口的雨，见证了我们最纯真的样子。",
            "谢谢那场雨，让我记住了那个夏天的你。",
        ],
        """[Intro]

[Verse 1]
校门口忽然下起雨 我没带伞站在原地
你从人群里跑过来 把外套披在我肩上
两个人挤在一把伞下 谁都没有说话
心跳声却比雨声 还要更清楚地响着

[Pre-Chorus]
那是我们最青涩的样子 什么都不懂
却记得那份心动 比什么都真实

[Chorus]
淋湿的校服还留着 那年夏天的味道
你的外套temporarily的温暖 是我最珍贵的记忆
后来我们各自 走向不同的远方
谢谢那场雨 让青春有了具体的形状

[Verse 2]
毕业以后我们 渐渐失去了联系
偶尔翻出那张 教室里的合照
你现在过得好吗 是否也会想起
那年夏天 我们淋在同一片雨里

[Pre-Chorus]
那是我们最青涩的样子 什么都不懂
却记得那份心动 比什么都真实

[Chorus]
淋湿的校服还留着 那年夏天的味道
你的外套temporarily的温暖 是我最珍贵的记忆
后来我们各自 走向不同的远方
谢谢那场雨 让青春有了具体的形状

[Bridge]
如果多年以后 我们又在雨里相遇
希望我们都还 记得那份纯真的心动

[Outro]
雨停了 阳光洒满校门口
谢谢那年夏天 淋湿了我最好的青春""",
    ),
    (
        "外卖小哥的招呼",
        "delivery_guy_greeting",
        "小区门口",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with light percussion tap, cheerful grounded male vocals, "
        "easygoing everyday-life pace, gentle uplifting chorus, "
        "BPM: 88, Key: G Major",
        [
            "外卖小哥的一句辛苦了，是陌生人给的小确幸。",
            "风里来雨里去的人，值得被认真感谢。",
            "简单的招呼，是这个城市最朴素的温柔。",
            "陌生人之间的善意，往往最打动人心。",
            "谢谢那些认真送餐的人，风雨无阻地准时到达。",
            "生活的温暖，藏在每一次简单的谢谢里。",
        ],
        """[Intro]

[Verse 1]
小区门口遇见外卖小哥 满头是汗
他笑着说辛苦了 麻烦帮我签收一下
我说其实辛苦的是你 风里来雨里去
他笑了笑说 这是我的工作 没关系

[Pre-Chorus]
简单的对话 却让人心里一暖
原来陌生人之间 也能这样善意相待

[Chorus]
外卖小哥的招呼 是城市里的小温柔
一句辛苦了 治愈了忙碌的一天
生活的美好 藏在这些平凡的瞬间
谢谢每一个 认真生活的普通人

[Verse 2]
后来我也学着 多说一句谢谢
看着他匆忙的背影 心里满是敬意
这个城市那么大 靠着无数个他们
才能这样便利地 运转着每一天

[Pre-Chorus]
简单的对话 却让人心里一暖
原来陌生人之间 也能这样善意相待

[Chorus]
外卖小哥的招呼 是城市里的小温柔
一句辛苦了 治愈了忙碌的一天
生活的美好 藏在这些平凡的瞬间
谢谢每一个 认真生活的普通人

[Bridge]
风雨中的身影 一直在努力奔跑
谢谢他们的坚持 温暖了这座城市

[Outro]
外卖小哥骑车远去 我拿着餐笑着上楼
谢谢这份朴素的温柔 治愈了平凡的一天""",
    ),
    (
        "旧书店的角落",
        "old_bookstore_corner",
        "旧书店",
        "folk",
        "healing",
        "Chinese folk, warm nylon-string guitar with soft ambient pad, calm introspective female vocals, "
        "slow contemplative pace with a gentle warm chorus, "
        "BPM: 70, Key: C Major",
        [
            "旧书店的角落，藏着不被打扰的安静。",
            "翻开一本旧书，也是翻开另一个人的思绪。",
            "书页泛黄的味道，是时间沉淀的证据。",
            "在喧闹的城市里，找一处安静也是一种治愈。",
            "读书不为别的，只为让心慢下来。",
            "谢谢这家旧书店，给了我一片安静的角落。",
        ],
        """[Intro]

[Verse 1]
旧书店的角落 摆着落灰的书架
我随手翻开一本 泛黄书页的味道
外面的世界很吵 这里却格外安静
坐下来读一会儿 心情也慢慢沉淀

[Pre-Chorus]
不用赶时间 不用想烦心的事
就这样安静地 和文字待一会儿

[Chorus]
旧书店的角落 是喧闹里的安静
翻开一页书 忘记了外面的纷争
不需要说话 也不需要陪伴
原来独处 也可以这样治愈

[Verse 2]
老板认得我了 会留新到的旧书
我们聊聊天 分享彼此喜欢的作者
这家小小的书店 成了我的秘密基地
每次心烦的时候 都想来这里坐坐

[Pre-Chorus]
不用赶时间 不用想烦心的事
就这样安静地 和文字待一会儿

[Chorus]
旧书店的角落 是喧闹里的安静
翻开一页书 忘记了外面的纷争
不需要说话 也不需要陪伴
原来独处 也可以这样治愈

[Bridge]
夕阳照进书店 洒在泛黄的书页上
这一刻的安静 是给自己最好的礼物

[Outro]
旧书店渐渐要打烊 我抱着新书走出门
谢谢这个角落 陪我度过了安静的午后""",
    ),
    (
        "热水袋",
        "hot_water_bottle",
        "冬夜被窝",
        "folk",
        "healing",
        "Chinese folk pop crossover, warm acoustic guitar with soft music-box accent, "
        "tender soothing female vocals, cozy slow tempo with a gentle chorus lift, "
        "BPM: 68, Key: D Major",
        [
            "一个热水袋，能焐热整个冬天的孤单。",
            "简单的温暖，是照顾自己最直接的方式。",
            "钻进被窝抱着它，好像也没那么冷了。",
            "生活的苦，也能被一点小小的暖意化解。",
            "学会照顾自己，从一个热水袋开始。",
            "谢谢这份小小的温暖，陪我度过每个冬夜。",
        ],
        """[Intro]

[Verse 1]
冬夜的被窝很冷 我灌满一个热水袋
抱在怀里的瞬间 整个人都暖和起来
一个人的冬天 也可以过得很踏实
学会了照顾自己 是长大最好的证明

[Pre-Chorus]
不需要谁来焐热 我可以焐热自己
这份简单的温暖 是给自己的礼物

[Chorus]
热水袋抱在怀里 焐热了整个夜晚
一个人也能 把日子过得温暖
不用等谁陪伴 自己就是自己的依靠
原来治愈 就是这样具体的温度

[Verse 2]
朋友说要不要 找个人一起过冬
我笑着说 先学会好好爱自己
灌满热水袋的时候 心里也很踏实
原来幸福 不一定要靠谁给予

[Pre-Chorus]
不需要谁来焐热 我可以焐热自己
这份简单的温暖 是给自己的礼物

[Chorus]
热水袋抱在怀里 焐热了整个夜晚
一个人也能 把日子过得温暖
不用等谁陪伴 自己就是自己的依靠
原来治愈 就是这样具体的温度

[Bridge]
窗外寒风呼啸 被窝里却很温暖
原来学会自爱 冬天也不再漫长

[Outro]
热水袋渐渐凉了 我却睡得很安稳
谢谢这份温暖 陪我度过孤单的冬夜""",
    ),
    (
        "共同好友的近况",
        "mutual_friend_update",
        "朋友聚会",
        "pop",
        "heartbreak",
        "Mandopop ballad, piano-led with subtle string swell, restrained emotional female vocals, "
        "quiet verses opening into a wide, cinematic chorus, "
        "BPM: 65, Key: D Minor",
        [
            "从共同好友那里听到你的近况，心还是会紧一下。",
            "假装不在意，其实每个字都听得很认真。",
            "我们不再联系，却还活在彼此的间接消息里。",
            "听说你过得很好，我笑着说那就好。",
            "有些关心，只能通过别人转达。",
            "谢谢那些近况，让我知道你一切安好。",
        ],
        """[Intro]

[Verse 1]
朋友聚会聊起近况 忽然提到了你的名字
我端着酒杯 假装若无其事地听着
听说你换了工作 也听说你很好
我笑着点头 心里却泛起一阵波澜

[Pre-Chorus]
明明已经不联系 却还是想知道你好不好
这份矛盾的关心 是分手后最诚实的心情

[Chorus]
共同好友的近况 是我唯一的消息来源
每一个字 我都听得格外认真
不敢直接问候 只能这样间接惦记
原来分手以后 关心也变得这样小心翼翼

[Verse 2]
聚会结束回到家 我躺在床上想了很久
原来即使分开 那份在乎也没有真正消失
只是学会了 把关心藏在心底
不打扰 也是一种迟来的温柔

[Pre-Chorus]
明明已经不联系 却还是想知道你好不好
这份矛盾的关心 是分手后最诚实的心情

[Chorus]
共同好友的近况 是我唯一的消息来源
每一个字 我都听得格外认真
不敢直接问候 只能这样间接惦记
原来分手以后 关心也变得这样小心翼翼

[Bridge]
也许有一天 我们能坦然地聊起彼此
那时候的祝福 会是真心实意的坦然

[Outro]
聚会渐渐散去 我笑着说晚安
谢谢那些近况 让我安心地放下惦记""",
    ),
    (
        "外卖备注的暗号",
        "delivery_note_code",
        "订餐界面",
        "pop",
        "heartbreak",
        "Mandopop, moody electric piano with subtle beat, wistful intimate female vocals, "
        "minimal verses building into a reflective, warm chorus, "
        "BPM: 73, Key: F Major",
        [
            "曾经的备注暗号，现在只能自己一个人用了。",
            "习惯性的备注，是分手后最难改的细节。",
            "点餐的默契，原来也需要重新学习。",
            "一个人的备注，简单又诚实。",
            "小小的习惯，藏着两个人的曾经。",
            "谢谢那些暗号，曾经让点餐都变得有趣。",
        ],
        """[Intro]

[Verse 1]
点外卖的备注框 我习惯性地写下
那个只有我们懂的暗号 却忽然停住了手
才想起 现在只有我一个人吃饭
不需要再暗示 谁该多留一份

[Pre-Chorus]
删掉重新写 备注变得简单又直接
原来连点餐 也需要重新适应一个人

[Chorus]
外卖备注的暗号 是我们的小默契
如今换成了 简单直白的需求
不是失去了浪漫 是学会了新的习惯
一个人也要 把日子过得认真

[Verse 2]
后来我也习惯了 一个人的点餐方式
不再需要暗号 只需要诚实地表达
生活渐渐地 找到了新的节奏
原来适应一个人 也是一种成长

[Pre-Chorus]
删掉重新写 备注变得简单又直接
原来连点餐 也需要重新适应一个人

[Chorus]
外卖备注的暗号 是我们的小默契
如今换成了 简单直白的需求
不是失去了浪漫 是学会了新的习惯
一个人也要 把日子过得认真

[Bridge]
也许有一天 我会有新的默契
但今天的简单 也一样值得被珍惜

[Outro]
外卖送到了 我笑着签收
谢谢那些暗号 曾经的甜蜜都值得被记住""",
    ),
    (
        "分手后的健身打卡",
        "post_breakup_fitness_checkin",
        "健身App",
        "pop",
        "heartbreak",
        "Mandopop, driving synth beat with emotional undertone, empowering but wistful female vocals, "
        "steady building groove into an anthemic chorus, "
        "BPM: 98, Key: E Minor",
        [
            "分手后开始健身，是给自己最好的报复方式。",
            "变强大不是为了让你后悔，是为了更爱自己。",
            "每一次打卡，都是走出难过的一小步。",
            "汗水流下来的时候，眼泪也跟着流走了。",
            "健身房里的自己，比任何时候都更专注。",
            "谢谢那段伤心，让我遇见了更好的自己。",
        ],
        """[Intro]

[Verse 1]
分手后的第一周 我走进了健身房
不是为了让你后悔 只是想找点事情做
汗水流下来的时候 眼泪也跟着掉了
但每一下坚持 都让我觉得更有力量

[Pre-Chorus]
朋友说这是报复性变美 我笑着摇摇头
其实只是想 找回那个自信的自己

[Chorus]
健身App的打卡 一天天地累积
伤心的日子 变成了向上的动力
不是为了谁 只是为了更好的自己
原来最好的疗愈 是靠自己站起来

[Verse 2]
慢慢地我发现 自己变得更加坚强
不只是身体 连心态也更加从容
偶尔想起你 也不再那么难过
因为我知道 自己正在变得更好

[Pre-Chorus]
朋友说这是报复性变美 我笑着摇摇头
其实只是想 找回那个自信的自己

[Chorus]
健身App的打卡 一天天地累积
伤心的日子 变成了向上的动力
不是为了谁 只是为了更好的自己
原来最好的疗愈 是靠自己站起来

[Bridge]
镜子里的自己 越来越有力量
谢谢那段伤心 教会我如何自我成长

[Outro]
健身App又完成了今天的目标 我笑着擦汗
谢谢分手 让我遇见了更强大的自己""",
    ),
    (
        "深夜的免费心理热线",
        "midnight_helpline",
        "深夜独自一人",
        "pop",
        "healing",
        "Mandopop, warm strings and soft piano, gentle reassuring female vocals, "
        "slow tender build into a hopeful, uplifting chorus, "
        "BPM: 72, Key: D Major",
        [
            "拨通那通电话，是我这周最勇敢的决定。",
            "陌生人的倾听，也能成为深夜的救命稻草。",
            "承认自己需要帮助，是勇敢而不是软弱。",
            "有些黑夜，需要一个声音陪你熬过去。",
            "求助不丢人，好好活着才最重要。",
            "谢谢那通电话，接住了那晚快要坠落的我。",
        ],
        """[Intro]

[Verse 1]
深夜里的房间很安静 心里却很喧闹
犹豫了很久 终于拨通了那个号码
电话那头传来 温柔又耐心的声音
我说着说着 眼泪就止不住地流

[Pre-Chorus]
她没有评判我 只是安静地聆听
原来被认真倾听 也是一种被爱着的感觉

[Chorus]
深夜的心理热线 接住了坠落的我
陌生人的温柔 治愈了那晚的绝望
求助不是软弱 是给自己一次机会
谢谢那通电话 陪我熬过了最难的夜晚

[Verse 2]
挂断电话以后 我看着窗外渐渐发白的天
心里的重量 好像被分担了一些
原来说出来 真的会好受很多
这份勇敢 是我送给自己最好的礼物

[Pre-Chorus]
她没有评判我 只是安静地聆听
原来被认真倾听 也是一种被爱着的感觉

[Chorus]
深夜的心理热线 接住了坠落的我
陌生人的温柔 治愈了那晚的绝望
求助不是软弱 是给自己一次机会
谢谢那通电话 陪我熬过了最难的夜晚

[Bridge]
天渐渐亮了 我也渐渐平静下来
原来最黑的夜 也会有光照进来

[Outro]
新的一天开始了 我深吸一口气
谢谢那通电话 让我知道自己并不孤单""",
    ),
    (
        "小区门口的银杏树",
        "gingko_tree_entrance",
        "秋天的小区",
        "pop",
        "healing",
        "Mandopop, warm acoustic guitar with soft strings, gentle nostalgic female vocals, "
        "unhurried autumn atmosphere, peaceful uplifting chorus, "
        "BPM: 80, Key: G Major",
        [
            "银杏叶落满地的时候，连烦恼都变得诗意了。",
            "每年秋天，都要认真欣赏一次这份金黄。",
            "生活很忙，但抬头看看树也是一种休息。",
            "季节的更替，提醒我们时间也在温柔前行。",
            "小小的风景，也能装满一整天的好心情。",
            "谢谢这棵树，年年都准时地美丽着。",
        ],
        """[Intro]

[Verse 1]
小区门口那棵银杏树 秋天又黄了
落叶铺满小路 像是金色的地毯
下班回家路过 忍不住停下脚步
拍一张照片 留住这份秋天的美好

[Pre-Chorus]
生活很忙碌 但抬头看看这片金黄
心里的疲惫 也跟着轻轻地飘散

[Chorus]
银杏树年年准时 铺满金色的诗意
简单的风景 治愈了忙碌的一天
不需要去远方 美好就在家门口
原来治愈 就是这样简单的相遇

[Verse 2]
邻居们都在树下 拍照留下这份秋天
孩子们踩着落叶 笑声传遍整条街
这样的场景 每年都让人期待
原来季节的温柔 从未让人失望

[Pre-Chorus]
生活很忙碌 但抬头看看这片金黄
心里的疲惫 也跟着轻轻地飘散

[Chorus]
银杏树年年准时 铺满金色的诗意
简单的风景 治愈了忙碌的一天
不需要去远方 美好就在家门口
原来治愈 就是这样简单的相遇

[Bridge]
风吹落几片叶子 落在我的肩膀上
这份温柔的巧合 是秋天给的礼物

[Outro]
银杏树叶继续飘落 小区渐渐安静下来
谢谢这棵树 年年为我们带来这份美好""",
    ),
    (
        "旧手账本",
        "old_planner_notebook",
        "书桌抽屉",
        "pop",
        "healing",
        "Mandopop, warm acoustic guitar with soft glockenspiel, tender reflective female vocals, "
        "gentle nostalgic build into an uplifting, hopeful chorus, "
        "BPM: 78, Key: D Major",
        [
            "翻开旧手账，看见的是一路走来的自己。",
            "密密麻麻的字迹，记录着曾经的努力。",
            "原来我比自己想象中更努力生活过。",
            "手账本里的小小勾选，是最实在的成就感。",
            "记录本身，就是对生活最温柔的坚持。",
            "谢谢这本手账，陪我认真地过了这么多天。",
        ],
        """[Intro]

[Verse 1]
书桌抽屉里的旧手账 翻开满是回忆
密密麻麻的字迹 记着每天的心情
原来那些以为很难的日子 都被认真写下
如今回看 才发现自己走了这么远

[Pre-Chorus]
每一页的勾选 都是踏实的证明
原来平凡的坚持 也值得被好好珍藏

[Chorus]
旧手账本翻开 是一路的成长足迹
那些小小的目标 慢慢地都实现
不用轰轰烈烈 认真记录就很好
原来治愈自己 就是看见自己的努力

[Verse 2]
如今我依然 保持着写手账的习惯
不为给谁看 只为记住每一个当下
未来的自己 也会像今天一样
翻开这些页面 感谢曾经认真生活的自己

[Pre-Chorus]
每一页的勾选 都是踏实的证明
原来平凡的坚持 也值得被好好珍藏

[Chorus]
旧手账本翻开 是一路的成长足迹
那些小小的目标 慢慢地都实现
不用轰轰烈烈 认真记录就很好
原来治愈自己 就是看见自己的努力

[Bridge]
合上手账本的瞬间 心里满满的踏实
原来最好的礼物 是好好记录的每一天

[Outro]
旧手账本放回抽屉 阳光洒满书桌
谢谢这些记录 见证了我认真生活的样子""",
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
        "category": "sv_v4_zh_folk_pop_mix_04",
        "title": "StateVerge V4 ZH · folk/pop x heartbreak/healing · batch 5",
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
