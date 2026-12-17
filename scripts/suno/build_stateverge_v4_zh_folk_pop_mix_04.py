#!/usr/bin/env python3
"""Build StateVerge Music V4 ZH — folk/pop x heartbreak/healing mix, batch 4 of ~8-9."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

OUT = Path(__file__).parent / "stateverge_music_v4_zh_folk_pop_mix_catalog_04.json"
BATCH_DATE = datetime.now().strftime("%Y%m%d")

TRACKS: list[tuple[str, str, str, str, str, str, list[str], str]] = [
    (
        "空信箱",
        "empty_mailbox",
        "楼下信箱",
        "folk",
        "heartbreak",
        "Chinese folk ballad, sparse acoustic guitar with soft cello undertone, "
        "quiet restrained male vocals, slow patient build into a warm final chorus, "
        "BPM: 65, Key: A Minor",
        [
            "以前盼着信箱有信，现在只盼着它空着。",
            "你写的信我读了很多遍，直到能背下来。",
            "邮差按时经过，你却再也没经过我的生活。",
            "信箱锈了一点，等待也旧了一点。",
            "有些等待，终究等成了习惯。",
            "谢谢那些信，让想念有了具体的形状。",
        ],
        """[Intro]

[Verse 1]
楼下的信箱 我每天都要看一眼
以前盼着有信 现在盼着的却是别的事情
你寄来的最后一封 我读了很多遍
纸都被翻软了 字迹却还很清晰

[Pre-Chorus]
邮差按时经过 却再没有你的字迹
我慢慢学着 不再每天都去看

[Chorus]
空信箱锈了一点 等待也旧了一点
我把你的信 收进最深的抽屉里面
不是舍不得等 是终于学会了放下
原来想念 也可以安静地收好

[Verse 2]
后来信箱渐渐地 堆满了别的信件
账单和广告 取代了曾经的期待
我不再每天张望 学着过好自己的日子
偶尔想起你的字迹 也只是轻轻一笑

[Pre-Chorus]
邮差按时经过 却再没有你的字迹
我慢慢学着 不再每天都去看

[Chorus]
空信箱锈了一点 等待也旧了一点
我把你的信 收进最深的抽屉里面
不是舍不得等 是终于学会了放下
原来想念 也可以安静地收好

[Bridge]
如果有一天 我又收到你的字迹
大概也只是 笑着回忆那段青涩

[Outro]
信箱依然锈着 却不再牵动心情
谢谢那些信 陪我写完了那段故事""",
    ),
    (
        "旧钥匙",
        "old_key",
        "钥匙串",
        "folk",
        "heartbreak",
        "Chinese folk, warm fingerpicked guitar with light mandolin accent, "
        "tender wistful female vocals, gentle unhurried build to the chorus, "
        "BPM: 71, Key: E Minor",
        [
            "钥匙串上那把旧钥匙，开不了任何门了。",
            "舍不得摘下来，好像摘了就真的结束了。",
            "它曾经通向一个家，现在只是一段回忆。",
            "有些钥匙，只用来打开曾经。",
            "摘下它的那天，也是真正告别的那天。",
            "谢谢那扇门，曾经愿意为我打开。",
        ],
        """[Intro]

[Verse 1]
钥匙串上那把旧钥匙 已经开不了任何门
我却一直没有摘下来 让它安静地挂着
它曾经通向 我们一起布置的家
现在只是 挂在钥匙串上的回忆

[Pre-Chorus]
朋友问我 怎么还留着它
我说习惯了 也没想过要拿掉

[Chorus]
旧钥匙还挂着 打不开任何门
却打开了 那些藏起来的想念
不是不肯放手 是需要一点时间
让这段故事 慢慢地画上句点

[Verse 2]
后来我搬了新家 配了新的钥匙
旧的那把 依然安静地挂在旁边
不是刻意留恋 只是舍不得删除
那段曾经真心 用心经营过的时光

[Pre-Chorus]
朋友问我 怎么还留着它
我说习惯了 也没想过要拿掉

[Chorus]
旧钥匙还挂着 打不开任何门
却打开了 那些藏起来的想念
不是不肯放手 是需要一点时间
让这段故事 慢慢地画上句点

[Bridge]
也许有一天 我会把它轻轻摘下
那时候的自己 应该已经真正释怀

[Outro]
钥匙串轻轻晃动 旧钥匙依然挂着
谢谢那扇门 曾经让我觉得有家可归""",
    ),
    (
        "末班地铁的对面座位",
        "subway_seat_across",
        "末班地铁",
        "folk",
        "heartbreak",
        "Chinese folk pop crossover, gentle acoustic guitar with soft ambient pad, "
        "quiet emotional female vocals, slow build with a wide, cinematic final chorus, "
        "BPM: 68, Key: D Minor",
        [
            "对面的座位空着，像我们之间的距离。",
            "末班车上的沉默，比争吵更让人心凉。",
            "曾经并肩坐着，现在却隔着一整节车厢。",
            "地铁到站的广播，像是在提醒该下车了。",
            "有些关系，走到终点站就该说再见。",
            "谢谢那些一起坐过的地铁，陪我们走了那么远。",
        ],
        """[Intro]

[Verse 1]
末班地铁很安静 你坐在我对面
中间隔着的距离 是我们吵架后的沉默
车厢广播报着站名 一站一站地经过
我们谁都没有开口 只是各自看着窗外

[Pre-Chorus]
曾经我们总是 挨着彼此坐着
不知道从什么时候 中间多了这段距离

[Chorus]
对面的座位 坐着最熟悉的陌生人
末班车载着我们 驶向不同的方向
到站广播响起 我们各自起身
原来有些故事 该在终点站结束

[Verse 2]
后来我们不再 一起坐末班地铁
各自在不同的时间 走不同的路线
偶尔在站台遇见 也只是礼貌地点头
曾经的亲密 变成了最遥远的距离

[Pre-Chorus]
曾经我们总是 挨着彼此坐着
不知道从什么时候 中间多了这段距离

[Chorus]
对面的座位 坐着最熟悉的陌生人
末班车载着我们 驶向不同的方向
到站广播响起 我们各自起身
原来有些故事 该在终点站结束

[Bridge]
车门关上的瞬间 我看着你的背影
原来目送 也是爱情最后的样子

[Outro]
末班地铁继续前行 车厢渐渐空了
谢谢那些同行的日子 陪我们走过一段路""",
    ),
    (
        "阳台种的番茄",
        "balcony_tomato",
        "阳台菜园",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with light wood-block percussion, "
        "cheerful grounded male vocals, easygoing pace with a satisfying chorus lift, "
        "BPM: 82, Key: G Major",
        [
            "自己种的番茄，酸甜里藏着满满的成就感。",
            "浇水施肥的日子，也是治愈自己的过程。",
            "看着它从花到果，比什么都让人开心。",
            "生活需要一点等待，就像番茄需要时间成熟。",
            "小小的收获，是给自己最好的奖励。",
            "谢谢这盆番茄，教会我耐心的意义。",
        ],
        """[Intro]

[Verse 1]
阳台上种的番茄 从种子到发芽
每天浇水的时候 心情也跟着期待
它慢慢长高 开出小小的黄花
我笑着拍照 像在记录一场奇迹

[Pre-Chorus]
生活很忙碌 但这份等待很值得
看着它一点点长大 也是治愈自己的过程

[Chorus]
阳台种的番茄 结出小小的果实
酸酸甜甜的滋味 是我认真生活的证据
不用惊天动地 简单的耕耘也很满足
原来幸福 就是这样慢慢长成

[Verse 2]
朋友说何必费这功夫 买菜多方便
我笑着说 这是属于我的小小仪式
每天看看它 忙碌的心也慢慢安定
原来照顾一株植物 也是照顾好自己

[Pre-Chorus]
生活很忙碌 但这份等待很值得
看着它一点点长大 也是治愈自己的过程

[Chorus]
阳台种的番茄 结出小小的果实
酸酸甜甜的滋味 是我认真生活的证据
不用惊天动地 简单的耕耘也很满足
原来幸福 就是这样慢慢长成

[Bridge]
摘下第一颗番茄 心里满满的成就
原来认真生活 就是最好的礼物

[Outro]
阳台的番茄又结了新果 阳光洒在叶子上
谢谢这份耐心 教会我慢慢等待也很好""",
    ),
    (
        "老同学的问候",
        "old_classmate_greeting",
        "同学群",
        "folk",
        "healing",
        "Chinese folk, warm acoustic guitar with soft harmonica, nostalgic conversational vocals, "
        "gentle storytelling pace, warm uplifting chorus, "
        "BPM: 78, Key: C Major",
        [
            "多年没联系的老同学，一句问候就拉近了距离。",
            "青春没有走远，只是暂时沉默着。",
            "老朋友的关心，是岁月给的礼物。",
            "被记得的感觉，永远都很珍贵。",
            "同学群里的问候，是成年人最朴素的温暖。",
            "谢谢那些没有断联的情谊。",
        ],
        """[Intro]

[Verse 1]
同学群里忽然弹出 一句好久不见
是当年坐在我后排 那个爱笑的同学
点开聊天框 时间好像一下子倒退
我们聊起当年的糗事 笑得停不下来

[Pre-Chorus]
多年不见的问候 却没有丝毫生疏
原来真正的情谊 经得起岁月的沉默

[Chorus]
老同学的问候 拉近了多年的距离
一句你还好吗 装着满满的惦记
青春没有走远 它只是换了个方式陪着
谢谢那些年 我们一起写下的故事

[Verse 2]
后来我们约着 找时间聚一聚
虽然大家都变了样 心却还是那么真
聊起各自的生活 有起伏也有成长
但那份纯粹的情谊 从来没有变过

[Pre-Chorus]
多年不见的问候 却没有丝毫生疏
原来真正的情谊 经得起岁月的沉默

[Chorus]
老同学的问候 拉近了多年的距离
一句你还好吗 装着满满的惦记
青春没有走远 它只是换了个方式陪着
谢谢那些年 我们一起写下的故事

[Bridge]
毕业照翻出来看 笑得那么灿烂
原来最好的礼物 是一直没走散的我们

[Outro]
同学群又热闹起来 满屏都是回忆
谢谢那些问候 让青春一直都在""",
    ),
    (
        "手冲咖啡的清晨",
        "morning_pour_over_coffee",
        "厨房台面",
        "folk",
        "healing",
        "Chinese folk pop crossover, warm acoustic guitar with soft jazzy piano touch, "
        "relaxed easygoing female vocals, unhurried morning groove, "
        "BPM: 86, Key: D Major",
        [
            "一杯手冲咖啡，是给早晨的仪式感。",
            "慢慢地磨豆冲泡，也是给自己的耐心练习。",
            "咖啡的香气，能唤醒疲惫的清晨。",
            "认真对待每一个早晨，是热爱生活的开始。",
            "小小的仪式感，撑起一整天的好心情。",
            "谢谢这杯咖啡，陪我开启崭新的一天。",
        ],
        """[Intro]

[Verse 1]
清晨的厨房台面 摆着手冲的器具
慢慢地磨豆 慢慢地注水画圈
咖啡的香气 飘满了整个房间
忙碌的一天 也从这份仪式感开始

[Pre-Chorus]
不用赶时间 就这样静静地等待
一杯咖啡的时间 也是属于自己的时间

[Chorus]
手冲咖啡的清晨 是给自己的礼物
慢慢地品味 唤醒了沉睡的心情
生活不用太快 留一点时间给自己
原来仪式感 就是这样简单的坚持

[Verse 2]
朋友说买速溶更方便 我笑着摇摇头
喜欢的就是 这份慢下来的过程
一杯咖啡的时间 足够整理好心情
带着这份好状态 迎接今天的挑战

[Pre-Chorus]
不用赶时间 就这样静静地等待
一杯咖啡的时间 也是属于自己的时间

[Chorus]
手冲咖啡的清晨 是给自己的礼物
慢慢地品味 唤醒了沉睡的心情
生活不用太快 留一点时间给自己
原来仪式感 就是这样简单的坚持

[Bridge]
阳光洒进厨房 咖啡还冒着热气
这样的清晨 值得被好好珍惜

[Outro]
咖啡杯见底了 我笑着走向新的一天
谢谢这杯咖啡 陪我开启美好的清晨""",
    ),
    (
        "客厅的合照",
        "living_room_photo",
        "客厅墙面",
        "pop",
        "heartbreak",
        "Mandopop ballad, piano and strings with subtle ambient textures, "
        "controlled aching female vocals, slow build into a cinematic, powerful chorus, "
        "BPM: 63, Key: D Minor",
        [
            "墙上的合照，是家里最后一件没换的东西。",
            "取下它需要勇气，留着它却更需要坚强。",
            "每次经过客厅，都要假装没看见它。",
            "有些痕迹，需要更多时间才能真正抹去。",
            "取下照片的那天，房子才真正变成一个人的家。",
            "谢谢那张照片，记录过我们最好的样子。",
        ],
        """[Intro]

[Verse 1]
客厅墙上那张合照 一直都没有取下
每次路过 都刻意地移开视线
朋友建议我 换一张自己的照片
我说好 却迟迟没有真正行动

[Pre-Chorus]
不是舍不得那个人 是舍不得那时的自己
那么快乐 那么相信永远的样子

[Chorus]
客厅的合照 还挂在原来的地方
我终于鼓起勇气 把它轻轻取下
不是要抹去回忆 是要给自己新的空间
原来放下 是从一面墙开始

[Verse 2]
取下照片的墙 留着浅浅的印记
我贴上新的画 盖住那段过去
房子渐渐地 有了新的样子
就像我的生活 也慢慢地翻开新的一页

[Pre-Chorus]
不是舍不得那个人 是舍不得那时的自己
那么快乐 那么相信永远的样子

[Chorus]
客厅的合照 还挂在原来的地方
我终于鼓起勇气 把它轻轻取下
不是要抹去回忆 是要给自己新的空间
原来放下 是从一面墙开始

[Bridge]
新的画挂上墙 阳光照进客厅
这个家 终于完全属于我自己

[Outro]
客厅焕然一新 心情也渐渐晴朗
谢谢那张照片 记录过我们最好的时光""",
    ),
    (
        "备用钥匙归还",
        "returning_spare_key",
        "楼下门口",
        "pop",
        "heartbreak",
        "Mandopop, minimal piano with subtle synth textures, restrained emotional female vocals, "
        "quiet verses opening into an expansive, reverb-drenched chorus, "
        "BPM: 66, Key: A Minor",
        [
            "归还备用钥匙的那一刻，才是真正的分手仪式。",
            "一把小小的钥匙，装着曾经的信任。",
            "递出去的手，比说再见更难。",
            "没有了钥匙，才知道自己真的不再有资格进入。",
            "归还的不只是钥匙，还有曾经的位置。",
            "谢谢那段被信任的日子。",
        ],
        """[Intro]

[Verse 1]
楼下门口 我们约好见最后一面
手里握着那把 你曾经给我的钥匙
递出去的时候 手心有点发凉
原来结束的仪式 可以这么安静

[Pre-Chorus]
你说了谢谢 我说不客气
简单的对话 装着说不完的心酸

[Chorus]
备用钥匙归还了 也归还了那份信任
从此我不再 有资格走进你的生活
转身离开的时候 风有点冷
原来分手最后 是这样平静的告别

[Verse 2]
后来我配了 属于自己的新钥匙
打开的是 完全属于我一个人的空间
偶尔想起那把 递出去的旧钥匙
也只是当作 曾经被爱过的证明

[Pre-Chorus]
你说了谢谢 我说不客气
简单的对话 装着说不完的心酸

[Chorus]
备用钥匙归还了 也归还了那份信任
从此我不再 有资格走进你的生活
转身离开的时候 风有点冷
原来分手最后 是这样平静的告别

[Bridge]
楼下的灯亮起来 我慢慢走远
原来告别 也可以这样体面

[Outro]
钥匙已经归还 我打开自己的新家门
谢谢那段信任 教会我如何好好告别""",
    ),
    (
        "旧手机里的语音",
        "old_voice_messages",
        "换新手机前",
        "pop",
        "heartbreak",
        "Mandopop, atmospheric synths with soft piano, breathy intimate female vocals, "
        "sparse opening building into an emotional, wide chorus, "
        "BPM: 67, Key: F Minor",
        [
            "换手机前才发现，还留着你的语音消息。",
            "听到你的声音，好像时间倒退了一样。",
            "删除键按下去，需要很大的勇气。",
            "有些声音，只能留在旧手机里了。",
            "备份的时候，我把这些语音单独留了下来。",
            "谢谢那些声音，曾经是我最安心的陪伴。",
        ],
        """[Intro]

[Verse 1]
换新手机前 整理着旧手机的文件
忽然翻到 你留的那些语音消息
点开播放 你的声音还是那么熟悉
时间好像倒退 回到我们最好的时候

[Pre-Chorus]
听着听着 眼泪就掉了下来
原来有些声音 从未真正走远

[Chorus]
旧手机里的语音 是最后的痕迹
你的声音 还留在这个小小的空间里
我犹豫要不要 把它备份留下
最后还是按下了 那个保存的按键

[Verse 2]
新手机换好了 那些语音也转移过来
不常听 但知道它在那里就很安心
原来放下一个人 不代表要删除所有
留一点温柔的痕迹 也是一种释怀

[Pre-Chorus]
听着听着 眼泪就掉了下来
原来有些声音 从未真正走远

[Chorus]
旧手机里的语音 是最后的痕迹
你的声音 还留在这个小小的空间里
我犹豫要不要 把它备份留下
最后还是按下了 那个保存的按键

[Bridge]
也许有一天 我会真正放下这些
但今天 我选择温柔地留着

[Outro]
旧手机静静地放着 语音安静地存着
谢谢那些声音 曾经温暖过我的世界""",
    ),
    (
        "健身房的镜子",
        "gym_mirror",
        "健身房",
        "pop",
        "healing",
        "Mandopop, energetic synths with driving beat, confident empowering female vocals, "
        "motivating upbeat groove, feel-strong anthemic chorus, "
        "BPM: 104, Key: E Major",
        [
            "镜子里的自己，一天天变得更有力量。",
            "汗水不会说谎，努力都写在身体里。",
            "健身不是为了别人的眼光，是为了自己的底气。",
            "每一次坚持，都是给自己的掌声。",
            "变强壮的不只是身体，还有面对生活的勇气。",
            "谢谢镜子里的自己，一直没有放弃。",
        ],
        """[Intro]

[Verse 1]
健身房的镜子 照着努力的自己
汗水湿透了衣服 呼吸变得急促
不是为了谁的眼光 只是想变得更好
每一次举起哑铃 都是在挑战自己

[Pre-Chorus]
镜子里的样子 一天天在改变
这份坚持 是我给自己最好的礼物

[Chorus]
健身房的镜子 见证了我的努力
汗水换来的 是越来越强的自己
不用和谁比较 只要超越昨天的自己
原来变强壮的 不只是身体的力量

[Verse 2]
朋友问我 坚持下去累不累
我笑着说 看着自己的改变就值得
生活的压力 在这里都能释放
每一次流汗 都是给自己的解压

[Pre-Chorus]
镜子里的样子 一天天在改变
这份坚持 是我给自己最好的礼物

[Chorus]
健身房的镜子 见证了我的努力
汗水换来的 是越来越强的自己
不用和谁比较 只要超越昨天的自己
原来变强壮的 不只是身体的力量

[Bridge]
镜子里的自己 笑得越来越自信
原来这份坚持 早已刻进了骨子里

[Outro]
健身房的灯还亮着 我擦着汗微笑
谢谢一直坚持的自己 变得越来越强大""",
    ),
    (
        "旧钢琴重新调音",
        "piano_retuned",
        "客厅钢琴",
        "pop",
        "healing",
        "Mandopop, warm acoustic piano leading with soft strings, tender hopeful female vocals, "
        "gentle build from intimate verse to a warm, uplifting chorus, "
        "BPM: 74, Key: G Major",
        [
            "重新调音的钢琴，是重新拾起的热爱。",
            "手指生疏了，但那份喜欢一直都在。",
            "弹错的音符也没关系，重要的是重新开始。",
            "有些热爱，值得花时间重新找回来。",
            "琴声响起的那一刻，好像找回了一部分的自己。",
            "谢谢那台钢琴，等我这么久才重新弹响。",
        ],
        """[Intro]

[Verse 1]
客厅角落的钢琴 蒙了很久的灰
今天终于请人 重新为它调好了音
手指放在琴键上 有点生疏又紧张
慢慢弹出第一个音符 心里泛起阵阵温暖

[Pre-Chorus]
好多年没有认真弹过 忘了这份快乐
原来重新开始 从来都不算太晚

[Chorus]
旧钢琴重新调音 弹出久违的旋律
生疏的手指 也在慢慢地找回感觉
不用弹得完美 只要重新拾起热爱
原来找回自己 就是这样简单的开始

[Verse 2]
每天练习一点点 手指渐渐灵活
弹错的音符 也不再让我气馁
这份重新拾起的热爱 让生活多了色彩
原来有些喜欢 值得花时间慢慢找回

[Pre-Chorus]
好多年没有认真弹过 忘了这份快乐
原来重新开始 从来都不算太晚

[Chorus]
旧钢琴重新调音 弹出久违的旋律
生疏的手指 也在慢慢地找回感觉
不用弹得完美 只要重新拾起热爱
原来找回自己 就是这样简单的开始

[Bridge]
琴声渐渐流畅 心里也越来越踏实
原来热爱这件事 从来不会真正消失

[Outro]
钢琴声在客厅回荡 阳光洒满房间
谢谢自己 重新找回了这份热爱""",
    ),
    (
        "阳台的星星灯",
        "balcony_string_lights",
        "夜晚阳台",
        "pop",
        "healing",
        "Mandopop, dreamy synth pads with soft acoustic guitar, warm airy female vocals, "
        "chill nighttime groove, cozy twinkling atmosphere, "
        "BPM: 90, Key: A Major",
        [
            "挂上星星灯的阳台，成了最治愈的小角落。",
            "不需要去很远的地方，家里也能有浪漫。",
            "小小的灯光，照亮了忙碌一天后的心情。",
            "给生活加一点仪式感，就是给自己加一点快乐。",
            "夜晚坐在灯光下，什么都不想也很舒服。",
            "谢谢这盏灯，温柔了每一个平凡的夜晚。",
        ],
        """[Intro]

[Verse 1]
阳台上挂起了 一串星星灯
夜晚坐在下面 忙碌的心慢慢安静
不需要去很远的地方 寻找浪漫
原来幸福 就藏在自己的小角落里

[Pre-Chorus]
灯光一闪一闪 像是在轻声安慰
今天的辛苦 都被这份温柔接住

[Chorus]
阳台的星星灯 照亮了小小的夜晚
一个人坐着 也觉得很满足很浪漫
生活需要一点 这样的仪式感
原来治愈自己 可以这么简单

[Verse 2]
朋友来家里做客 都说这里很温馨
我笑着说 这是留给自己的小惊喜
每天回家看到这盏灯 心情就变好
原来幸福 真的可以自己创造

[Pre-Chorus]
灯光一闪一闪 像是在轻声安慰
今天的辛苦 都被这份温柔接住

[Chorus]
阳台的星星灯 照亮了小小的夜晚
一个人坐着 也觉得很满足很浪漫
生活需要一点 这样的仪式感
原来治愈自己 可以这么简单

[Bridge]
星星灯还亮着 夜色渐渐深了
这份小小的温柔 陪我度过每一个夜晚

[Outro]
阳台的灯光依然闪烁 我笑着起身回屋
谢谢这盏灯 温柔了我平凡的生活""",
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
        "category": "sv_v4_zh_folk_pop_mix_03",
        "title": "StateVerge V4 ZH · folk/pop x heartbreak/healing · batch 4",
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
