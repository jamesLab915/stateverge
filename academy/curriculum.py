"""Original Academy curriculum. Not copied from commercial books or exams."""

from __future__ import annotations

FORBIDDEN_PHRASES = (
    "passing score",
    "cut score",
    "official ged level",
    "official elp",
    "145",
    "官方及格",
    "通过分数",
    "官方等级",
    "certified ged",
)

CHARACTERS = (
    {
        "id": "james",
        "name": "James",
        "role_zh": "英语初学者",
        "role_en": "English learner",
        "look_zh": "成年男性，短黑发，海军蓝夹克，语速偏慢。",
        "look_en": "Adult man, short black hair, navy jacket, speaks a little slowly.",
        "voice_zh": "尚未绑定声音。未批准前不生成配音。",
        "voice_en": "No voice is bound. Do not generate audio before approval.",
    },
    {
        "id": "emma",
        "name": "Emma",
        "role_zh": "美国本地英语使用者，咖啡店店员",
        "role_en": "American English speaker, cafe barista",
        "look_zh": "成年女性，低发髻，绿色围裙。",
        "look_en": "Adult woman, low bun, green apron.",
        "voice_zh": "尚未绑定声音。未批准前不生成配音。",
        "voice_en": "No voice is bound. Do not generate audio before approval.",
    },
)

VIDEO_LAB = {
    "channel": "REAL LIFE ENGLISH USA",
    "tagline": "Learn English Through Real Life.",
    "status": "not_started",
    "batch_allowed": False,
    "test_clip": None,
    "spec": {
        "main": "1920x1080, 16:9, 30fps, about 10 minutes",
        "shorts": "1080x1920, 9:16, 30fps, 3 clips, about 30 seconds each",
        "first_episode": "Ordering Coffee in America",
    },
    "reason_zh": "未批准。本阶段只保存文字课和角色设定，不生成视频、不调用视频 API。",
    "reason_en": "Not approved. This phase stores the text lesson and character notes only. No video and no video API.",
}

TRACKS = {
    "foundations": {"levels": ["L0"], "zh": "英语基础", "en": "English Foundations"},
    "survival": {"levels": ["L0", "L1"], "zh": "生活英语", "en": "Survival ESL"},
    "academic": {"levels": ["L1", "L2"], "zh": "学术英语入门", "en": "Academic ESL"},
    "ged_prep": {"levels": ["L2", "L3"], "zh": "GED 预备练习", "en": "GED preparation practice"},
    "college": {"levels": ["L4"], "zh": "社区大学预备", "en": "College readiness"},
}

LEVELS = {
    "L0": {"zh": "内部 Level 0 · 英语基础", "en": "Internal Level 0 · English Foundations"},
    "L1": {"zh": "内部 Level 1 · 生活英语", "en": "Internal Level 1 · Survival ESL"},
    "L2": {"zh": "内部 Level 2 · 学术英语", "en": "Internal Level 2 · Academic ESL"},
    "L3": {"zh": "内部 Level 3 · GED 预备", "en": "Internal Level 3 · GED Preparation"},
    "L4": {"zh": "内部 Level 4 · 大学预备", "en": "Internal Level 4 · College Readiness"},
}


def _q(qid: str, topic: str, prompt_zh: str, prompt_en: str, choices: list[tuple[str, str, str]], answer: str, explain_zh: str, explain_en: str) -> dict:
    return {
        "id": qid,
        "topic": topic,
        "prompt_zh": prompt_zh,
        "prompt_en": prompt_en,
        "choices": [{"id": cid, "zh": zh, "en": en} for cid, zh, en in choices],
        "answer": answer,
        "explain_zh": explain_zh,
        "explain_en": explain_en,
    }


LESSONS: list[dict] = [
    {
        "id": "l0-hello",
        "level": "L0",
        "minutes": 45,
        "status": "published",
        "title_zh": "打招呼与数字 1–10",
        "title_en": "Greetings and numbers 1–10",
        "objectives_zh": ["用英语打招呼和回应", "听懂并说出数字 1 到 10", "用一句完整的话介绍自己的名字"],
        "objectives_en": ["Greet someone and answer", "Recognize and say numbers 1 through 10", "Say your name in a full sentence"],
        "explain_zh": "先用中文记住场景：你走进教室或商店，对方先说话。英语里常见的第一句是 Hello 或 Hi。回应可以同样说 Hi，再加上自己的名字：Hi, I'm Mei。数字 one 到 ten 是后面付钱、坐车、看病都会用到的基础。这一课先把声音和意思连起来，不要求语法术语。",
        "explain_en": "You walk into a classroom or a shop and the other person speaks first. A common first line is Hello or Hi. You can answer with Hi and your name: Hi, I'm Mei. The numbers one through ten show up when you pay, ride, or visit a clinic. Connect the sound to the meaning before you study grammar names.",
        "vocab": [
            {"en": "hello", "zh": "你好", "example_en": "Hello, I'm Mei.", "example_zh": "你好，我是 Mei。"},
            {"en": "hi", "zh": "嗨", "example_en": "Hi, how are you?", "example_zh": "嗨，你好吗？"},
            {"en": "I'm", "zh": "我是", "example_en": "I'm a new student.", "example_zh": "我是新生。"},
            {"en": "one … ten", "zh": "一到十", "example_en": "I need two coffees.", "example_zh": "我要两杯咖啡。"},
        ],
        "listening": {
            "lines": [
                {"speaker": "Emma", "en": "Hi. What is your name?", "zh": "嗨。你叫什么名字？"},
                {"speaker": "James", "en": "Hi. I'm James.", "zh": "嗨。我是 James。"},
            ]
        },
        "speaking_zh": "对着手机大声说：Hi, I'm （你的名字）.",
        "speaking_en": "Say aloud: Hi, I'm (your name).",
        "speaking_target": "Hi, I'm Mei.",
        "reading_zh": "James is a new student. He says, Hello, I'm James. The teacher says, Hi, James.",
        "reading_en": "James is a new student. He says, Hello, I'm James. The teacher says, Hi, James.",
        "reading_gloss_zh": "James 是新生。他说：你好，我是 James。老师说：嗨，James。",
        "math": None,
        "writing_zh": "用英语写三句：打招呼、名字、一个数字。写完后自己朗读一遍。",
        "writing_en": "Write three English sentences: a greeting, your name, and one number. Then read them aloud.",
        "review_zh": "明天见到人时先说 Hi，再说 I'm 和你的名字。把 one 到 ten 按顺序说一遍。",
        "review_en": "Tomorrow, say Hi, then I'm and your name. Count from one to ten in order.",
        "quiz": [
            _q(
                "l0-hello-1",
                "greeting",
                "对方说 Hi。哪一句是合适的回应？",
                "Someone says Hi. Which reply fits?",
                [("a", "Hi, I'm Mei.", "Hi, I'm Mei."), ("b", "Book table yesterday.", "Book table yesterday."), ("c", "Ten is a color.", "Ten is a color.")],
                "a",
                "Hi 用来打招呼。I'm 后面接名字，是完整而自然的一句。",
                "Hi returns the greeting. I'm plus your name is a complete, natural sentence.",
            ),
            _q(
                "l0-hello-2",
                "numbers",
                "three 是哪一个数字？",
                "Which number is three?",
                [("a", "2", "2"), ("b", "3", "3"), ("c", "8", "8")],
                "b",
                "one, two, three。three 是 3。",
                "one, two, three. Three is 3.",
            ),
            _q(
                "l0-hello-3",
                "sentence",
                "哪一句语法完整？",
                "Which sentence is complete?",
                [("a", "I'm James.", "I'm James."), ("b", "Name James hello.", "Name James hello."), ("c", "Ten hello book.", "Ten hello book.")],
                "a",
                "I'm James. 有主语和动词，是完整句。",
                "I'm James. has a subject and a verb. It is a complete sentence.",
            ),
        ],
    },
    {
        "id": "l0-operations",
        "level": "L0",
        "minutes": 50,
        "status": "published",
        "title_zh": "四则运算怎么说",
        "title_en": "How to say the four operations",
        "objectives_zh": ["说出加、减、乘、除的英语", "读出一道简单算式", "用英语回答一位数运算"],
        "objectives_en": ["Say add, subtract, multiply, and divide", "Read a simple equation", "Answer a one-digit operation in English"],
        "explain_zh": "中文先确认符号：加是 plus，减是 minus，乘是 times，除是 divided by。等号读 equals。例如 2+3=5 读作 two plus three equals five。这一课只练一位数，目的是把课堂数学和英语声音绑在一起。它不是入学考试，也不是任何官方数学测试。",
        "explain_en": "Plus means add, minus means subtract, times means multiply, and divided by means divide. The equals sign is read equals. 2+3=5 is two plus three equals five. This lesson uses one-digit numbers only. It is not an admissions test and not an official math exam.",
        "vocab": [
            {"en": "plus", "zh": "加", "example_en": "Two plus three equals five.", "example_zh": "二加三等于五。"},
            {"en": "minus", "zh": "减", "example_en": "Nine minus four equals five.", "example_zh": "九减四等于五。"},
            {"en": "times", "zh": "乘", "example_en": "Two times four equals eight.", "example_zh": "二乘四等于八。"},
            {"en": "divided by", "zh": "除以", "example_en": "Eight divided by two equals four.", "example_zh": "八除以二等于四。"},
            {"en": "equals", "zh": "等于", "example_en": "Six equals six.", "example_zh": "六等于六。"},
        ],
        "listening": {
            "lines": [
                {"speaker": "Emma", "en": "What is four plus one?", "zh": "四加一是多少？"},
                {"speaker": "James", "en": "Four plus one equals five.", "zh": "四加一等于五。"},
            ]
        },
        "speaking_zh": "朗读：Four plus one equals five.",
        "speaking_en": "Read aloud: Four plus one equals five.",
        "speaking_target": "Four plus one equals five.",
        "reading_zh": "Mei buys two apples and three apples. Two plus three equals five.",
        "reading_en": "Mei buys two apples and three apples. Two plus three equals five.",
        "reading_gloss_zh": "Mei 买了两个苹果和三个苹果。二加三等于五。",
        "math": {"note_zh": "只练习一位数四则运算。", "note_en": "One-digit operations only."},
        "writing_zh": "用英语写出：6-1=5 和 3×2=6。",
        "writing_en": "Write in English: 6-1=5 and 3×2=6.",
        "review_zh": "把 plus、minus、times、divided by、equals 各造一个算式并读出来。",
        "review_en": "Make one equation each for plus, minus, times, divided by, and equals, then read them.",
        "quiz": [
            _q("l0-op-1", "operations", "plus 的意思是？", "What does plus mean?", [("a", "加", "add"), ("b", "减", "subtract"), ("c", "等于", "equals")], "a", "plus 是加号的读法。", "Plus is the word for the add sign."),
            _q("l0-op-2", "operations", "8-3 用英语怎么读？", "How do you read 8-3?", [("a", "eight minus three", "eight minus three"), ("b", "eight times three", "eight times three"), ("c", "eight plus three", "eight plus three")], "a", "减号读 minus。", "The subtract sign is read minus."),
            _q("l0-op-3", "arithmetic", "2×4 等于多少？", "What is 2 times 4?", [("a", "6", "6"), ("b", "8", "8"), ("c", "12", "12")], "b", "二乘四等于八。", "Two times four equals eight."),
        ],
    },
    {
        "id": "l1-coffee",
        "level": "L1",
        "minutes": 60,
        "status": "published",
        "title_zh": "在美国点咖啡",
        "title_en": "Ordering coffee in America",
        "objectives_zh": ["打招呼并点一杯咖啡", "说出冷热和杯子大小", "付款并索取收据", "礼貌告别"],
        "objectives_en": ["Greet the barista and order a coffee", "Choose hot or iced and a cup size", "Pay and ask for a receipt", "Say a polite goodbye"],
        "explain_zh": "这是文字场景课，不是视频。James 是初学者，Emma 是咖啡店店员。顺序通常是：问候、饮品、热或冰、大小、付款、收据、告别。Could I have… 比 I want… 更礼貌。收据是 receipt。本课不涉及真实店名，也不代替任何付费教材。",
        "explain_en": "This is a text scene, not a video. James is the learner. Emma is the barista. The usual order is greeting, drink, hot or iced, size, payment, receipt, goodbye. Could I have… is more polite than I want…. A receipt is the paper record of payment. No real shop name is used.",
        "vocab": [
            {"en": "could I have", "zh": "我可以点……吗", "example_en": "Could I have a coffee, please?", "example_zh": "我可以点一杯咖啡吗？"},
            {"en": "hot", "zh": "热的", "example_en": "A hot latte, please.", "example_zh": "请来一杯热拿铁。"},
            {"en": "iced", "zh": "冰的", "example_en": "An iced latte, please.", "example_zh": "请来一杯冰拿铁。"},
            {"en": "medium", "zh": "中杯", "example_en": "A medium coffee, please.", "example_zh": "请来一杯中杯咖啡。"},
            {"en": "receipt", "zh": "收据", "example_en": "Could I have a receipt, please?", "example_zh": "请给我收据，好吗？"},
            {"en": "have a good day", "zh": "祝你有美好的一天", "example_en": "Thank you. Have a good day.", "example_zh": "谢谢。祝你有美好的一天。"},
        ],
        "listening": {
            "lines": [
                {"speaker": "Emma", "en": "Hi. What can I get for you?", "zh": "嗨。你想点什么？"},
                {"speaker": "James", "en": "Could I have a medium hot latte, please?", "zh": "我可以点一杯中杯热拿铁吗？"},
                {"speaker": "Emma", "en": "Sure. That is four dollars.", "zh": "好的。四美元。"},
                {"speaker": "James", "en": "Could I have a receipt, please?", "zh": "请给我收据，好吗？"},
                {"speaker": "Emma", "en": "Here you go. Have a good day.", "zh": "给您。祝你有美好的一天。"},
                {"speaker": "James", "en": "Thank you. You too.", "zh": "谢谢。你也是。"},
            ]
        },
        "speaking_zh": "完整说出：Could I have a medium hot latte, please?",
        "speaking_en": "Say the full line: Could I have a medium hot latte, please?",
        "speaking_target": "Could I have a medium hot latte, please?",
        "reading_zh": "James orders a medium hot latte. He pays four dollars and asks for a receipt. Emma says, Have a good day.",
        "reading_en": "James orders a medium hot latte. He pays four dollars and asks for a receipt. Emma says, Have a good day.",
        "reading_gloss_zh": "James 点了一杯中杯热拿铁。他付了四美元，并要了收据。Emma 说：祝你有美好的一天。",
        "math": {"note_zh": "金额只用于对话，不作为税务或小费规则。", "note_en": "The price is only for the dialogue, not a tax or tip rule."},
        "writing_zh": "把点单写成四步：问候、饮品和冷热、大小、收据。每步一句英语。",
        "writing_en": "Write the order in four steps: greeting, drink and temperature, size, receipt. One English sentence each.",
        "review_zh": "不看课文，按问候、点单、冷热、大小、付款、收据、告别说一遍。",
        "review_en": "Without the text, say the path: greeting, order, temperature, size, payment, receipt, goodbye.",
        "quiz": [
            _q("l1-coffee-1", "polite_order", "哪一句更适合向店员点单？", "Which line is the better order?", [("a", "Could I have a coffee, please?", "Could I have a coffee, please?"), ("b", "Give coffee now.", "Give coffee now."), ("c", "I coffee medium want.", "I coffee medium want.")], "a", "Could I have… please 是礼貌的请求。", "Could I have… please is a polite request."),
            _q("l1-coffee-2", "temperature", "iced 的意思是？", "What does iced mean?", [("a", "热的", "hot"), ("b", "冰的", "with ice"), ("c", "收据", "receipt")], "b", "iced 表示加冰、冰的。热的是 hot。", "Iced means served with ice. Hot is the other temperature word in this lesson."),
            _q("l1-coffee-3", "receipt", "付款后想要凭证，你说什么？", "You want proof of payment. What do you say?", [("a", "Could I have a receipt, please?", "Could I have a receipt, please?"), ("b", "Could I have a window, please?", "Could I have a window, please?"), ("c", "Have a good day.", "Have a good day.")], "a", "receipt 是收据。Have a good day 是告别。", "A receipt is the payment record. Have a good day is a goodbye."),
        ],
    },
    {
        "id": "l2-fractions",
        "level": "L2",
        "minutes": 55,
        "status": "published",
        "title_zh": "分数、百分比和数学英语",
        "title_en": "Fractions, percent, and math English",
        "objectives_zh": ["读出二分之一和四分之一", "用英语说出一个百分数", "计算 10% 这样的简单百分比"],
        "objectives_en": ["Read one half and one quarter", "Say a percent in English", "Compute a simple percent such as 10 percent"],
        "explain_zh": "学术场景里，老师会说 one half、one quarter、ten percent。中文先对应：1/2 是二分之一，1/4 是四分之一，10% 是百分之十。计算时，10% of 50 就是 50 的十分之一，等于 5。这些是原创练习，用来练语言和基础数量感，不能用来预测任何正式考试。",
        "explain_en": "In class you will hear one half, one quarter, and ten percent. One half is 1/2, one quarter is 1/4, and ten percent is 10%. Ten percent of 50 is 5. These original items practice language and basic quantity. They do not predict any official exam.",
        "vocab": [
            {"en": "one half", "zh": "二分之一", "example_en": "One half of ten is five.", "example_zh": "十的二分之一是五。"},
            {"en": "one quarter", "zh": "四分之一", "example_en": "One quarter of eight is two.", "example_zh": "八的四分之一是二。"},
            {"en": "percent", "zh": "百分之", "example_en": "Ten percent of fifty is five.", "example_zh": "五十的百分之十是五。"},
            {"en": "of", "zh": "……的（用于比例）", "example_en": "Half of the class is here.", "example_zh": "一半的学生在这里。"},
        ],
        "listening": {
            "lines": [
                {"speaker": "Emma", "en": "What is one half of ten?", "zh": "十的一半是多少？"},
                {"speaker": "James", "en": "One half of ten is five.", "zh": "十的一半是五。"},
            ]
        },
        "speaking_zh": "朗读：Ten percent of fifty is five.",
        "speaking_en": "Read aloud: Ten percent of fifty is five.",
        "speaking_target": "Ten percent of fifty is five.",
        "reading_zh": "A class has 20 students. One quarter of the class is 5 students. Ten percent of 20 is 2.",
        "reading_en": "A class has 20 students. One quarter of the class is 5 students. Ten percent of 20 is 2.",
        "reading_gloss_zh": "一个班有 20 名学生。四分之一是 5 人。20 的百分之十是 2。",
        "math": {"note_zh": "百分数练习限于 10% 和 50% 的整数结果。", "note_en": "Percent practice is limited to whole-number results for 10% and 50%."},
        "writing_zh": "用英语写两句：一个分数句，一个百分比句。",
        "writing_en": "Write two English sentences: one fraction sentence and one percent sentence.",
        "review_zh": "用实物（一张纸）折出 one half 和 one quarter，并用英语说出来。",
        "review_en": "Fold a sheet of paper into one half and one quarter, and say the words.",
        "quiz": [
            _q("l2-fr-1", "fractions", "one half of 10 等于？", "What is one half of 10?", [("a", "2", "2"), ("b", "5", "5"), ("c", "10", "10")], "b", "二分之一就是除以 2。10÷2=5。", "One half means divide by 2. 10÷2=5."),
            _q("l2-fr-2", "fractions", "one quarter 是？", "What is one quarter?", [("a", "1/2", "1/2"), ("b", "1/4", "1/4"), ("c", "4/1", "4/1")], "b", "quarter 是四份中的一份，即 1/4。", "A quarter is one of four equal parts, 1/4."),
            _q("l2-fr-3", "percent", "10% of 50 等于？", "What is 10 percent of 50?", [("a", "5", "5"), ("b", "10", "10"), ("c", "15", "15")], "a", "10% 是十分之一。50 的十分之一是 5。", "10 percent is one tenth. One tenth of 50 is 5."),
        ],
    },
    {
        "id": "l2-reading",
        "level": "L2",
        "minutes": 60,
        "status": "published",
        "title_zh": "短文：社区学院的英语课",
        "title_en": "Short reading: English class at a community college",
        "objectives_zh": ["读懂一段 80 词左右的说明文", "找出主旨", "用英语写出一个原因"],
        "objectives_en": ["Read a short explanation of about 80 words", "Find the main idea", "Write one reason in English"],
        "explain_zh": "阅读时先问：这段话主要在说什么。不要逐词翻译完全文后再做题。第一句常常给出主题。本段是原创说明，不是任何学校的招生广告，也不承诺学分或录取。",
        "explain_en": "Ask first: what is the main point? Do not translate every word before you answer. The first sentence often states the topic. This paragraph is original. It is not a college advertisement and it does not promise credit or admission.",
        "vocab": [
            {"en": "community college", "zh": "社区学院", "example_en": "She studies at a community college.", "example_zh": "她在一所社区学院学习。"},
            {"en": "adult learner", "zh": "成人学习者", "example_en": "Many adult learners work during the day.", "example_zh": "许多成人学习者白天上班。"},
            {"en": "schedule", "zh": "时间表", "example_en": "The evening class fits her schedule.", "example_zh": "晚间课程适合她的时间表。"},
            {"en": "practice", "zh": "练习", "example_en": "They practice speaking every week.", "example_zh": "他们每周练习口语。"},
        ],
        "listening": {
            "lines": [
                {"speaker": "James", "en": "I work in the day, so I need an evening class.", "zh": "我白天工作，所以我需要晚间课程。"},
                {"speaker": "Emma", "en": "An evening class can fit your schedule.", "zh": "晚间课程可以配合你的时间表。"},
            ]
        },
        "speaking_zh": "用一句话说明你为什么需要晚上上课，或为什么现在的时间适合你。",
        "speaking_en": "Say one sentence about why you need an evening class, or why your current time works.",
        "speaking_target": "I work in the day, so I need an evening class.",
        "reading_zh": "Many adult learners in the United States study English at a community college. They often work during the day, so evening classes fit their schedule. A good class gives time to read, write, and practice speaking. A class schedule is not a promise of a job or a degree. Students still need to check the rules of their own school.",
        "reading_en": "Many adult learners in the United States study English at a community college. They often work during the day, so evening classes fit their schedule. A good class gives time to read, write, and practice speaking. A class schedule is not a promise of a job or a degree. Students still need to check the rules of their own school.",
        "reading_gloss_zh": "美国许多成人学习者在社区学院学英语。他们常常白天工作，所以晚间课程更适合。好的课会留出阅读、写作和口语练习的时间。课表不是工作或学位的承诺。学生仍要核对自己学校的规定。",
        "math": None,
        "writing_zh": "用英语写两句：你是 adult learner 的哪一种情况，以及你这周能练习口语的一天。",
        "writing_en": "Write two English sentences: your situation as an adult learner, and one day this week when you can practice speaking.",
        "review_zh": "合上课文，用中文说出主旨，再用英语说出 evening class 和 schedule。",
        "review_en": "Close the text. Say the main idea in Chinese, then say evening class and schedule in English.",
        "quiz": [
            _q(
                "l2-read-1",
                "main_idea",
                "这段话的主旨是什么？",
                "What is the main idea?",
                [
                    ("a", "成人学习者常在社区学院按自己的时间学英语。", "Adult learners often study English at a community college around their schedule."),
                    ("b", "晚间课程保证获得学位。", "An evening class guarantees a degree."),
                    ("c", "所有学生白天都不工作。", "No student works during the day."),
                ],
                "a",
                "首句点出地点和学习者，第二句说明时间安排。学位承诺被原文否定。",
                "The first sentence names the learners and the place. The next sentence explains schedule. The text rejects a degree promise.",
            ),
            _q(
                "l2-read-2",
                "detail",
                "为什么文中提到晚间课程？",
                "Why does the text mention evening classes?",
                [
                    ("a", "因为许多人白天工作。", "Because many people work during the day."),
                    ("b", "因为晚间课程一定更便宜。", "Because evening classes are always cheaper."),
                    ("c", "因为学校不开白天的课。", "Because schools never open in the day."),
                ],
                "a",
                "原文用 so 连接：白天工作，所以晚间课更合适。文中没有价格。",
                "The word so links day work to evening classes. The text says nothing about price.",
            ),
            _q(
                "l2-read-3",
                "vocabulary",
                "schedule 在这一课里最接近的意思是？",
                "In this lesson, schedule is closest to which meaning?",
                [("a", "时间安排", "a time plan"), ("b", "收据", "a receipt"), ("c", "百分号", "a percent sign")],
                "a",
                "schedule 是时间表。收据是 receipt。",
                "A schedule is a time plan. A receipt is the payment record from the coffee lesson.",
            ),
        ],
    },
    {
        "id": "l3-math-bill",
        "level": "L3",
        "minutes": 60,
        "status": "published",
        "title_zh": "应用题：账单上的百分之十",
        "title_en": "Word problem: ten percent of a bill",
        "objectives_zh": ["读懂一道英语应用题", "把百分之十转成除以十", "用完整句报告答案"],
        "objectives_en": ["Read one English word problem", "Turn ten percent into divide by ten", "Report the answer in a full sentence"],
        "explain_zh": "先用中文写出已知数：账单 40 美元，要找其中的 10%。再翻译关系：ten percent of forty。最后计算：40 的十分之一是 4。这是内部练习题，由本平台原创。它不是 GED 原题，做对也不表示达到任何正式考试的要求。正式考试规则只以 GED Testing Service 公布的信息为准，本平台不转载这些规则。",
        "explain_en": "First write the known number in your own language: a forty-dollar bill, and you need 10% of it. Then read the relation: ten percent of forty. Then compute: one tenth of 40 is 4. This item was written for this platform. It is not an official exam item, and a correct answer does not show that you meet any official test requirement. Official rules stay with GED Testing Service. This platform does not copy those rules.",
        "vocab": [
            {"en": "bill", "zh": "账单", "example_en": "The bill is forty dollars.", "example_zh": "账单是四十美元。"},
            {"en": "of", "zh": "……的", "example_en": "Ten percent of the bill is four dollars.", "example_zh": "账单的百分之十是四美元。"},
            {"en": "dollar", "zh": "美元", "example_en": "Four dollars.", "example_zh": "四美元。"},
        ],
        "listening": {
            "lines": [
                {"speaker": "Emma", "en": "The bill is forty dollars. What is ten percent of the bill?", "zh": "账单是四十美元。账单的百分之十是多少？"},
                {"speaker": "James", "en": "Ten percent of forty dollars is four dollars.", "zh": "四十美元的百分之十是四美元。"},
            ]
        },
        "speaking_zh": "完整回答：Ten percent of forty dollars is four dollars.",
        "speaking_en": "Answer in full: Ten percent of forty dollars is four dollars.",
        "speaking_target": "Ten percent of forty dollars is four dollars.",
        "reading_zh": "Mei reads a cafe bill for forty dollars. She wants to estimate ten percent of the bill. Ten percent means one tenth. One tenth of forty is four. She says, Ten percent of forty dollars is four dollars. This practice bill is not a tax form.",
        "reading_en": "Mei reads a cafe bill for forty dollars. She wants to estimate ten percent of the bill. Ten percent means one tenth. One tenth of forty is four. She says, Ten percent of forty dollars is four dollars. This practice bill is not a tax form.",
        "reading_gloss_zh": "Mei 看到一张四十美元的咖啡账单。她想估算百分之十。百分之十就是十分之一。四十的十分之一是四。她说：四十美元的百分之十是四美元。这不是税表。",
        "math": {"note_zh": "只含一个百分数步骤。", "note_en": "One percent step only."},
        "writing_zh": "自己编一道不超过 20 美元、求 10% 的英语应用题，并写出答案句。",
        "writing_en": "Write your own English word problem for 10% of a bill under 20 dollars, plus the answer sentence.",
        "review_zh": "把 10%、1/10、÷10 三个说法并排写下来，各配一个数字例子。",
        "review_en": "Write 10%, one tenth, and divide by 10 side by side, each with a number example.",
        "quiz": [
            _q("l3-bill-1", "percent_word_problem", "账单是 40 美元。10% 是多少美元？", "The bill is 40 dollars. What is 10 percent?", [("a", "4", "4"), ("b", "8", "8"), ("c", "14", "14")], "a", "10% 等于除以 10。40÷10=4。", "10 percent means divide by 10. 40÷10=4."),
            _q("l3-bill-2", "math_language", "ten percent of forty 里，of 表示？", "In ten percent of forty, what does of mark?", [("a", "求这个数量中的一部分", "a part of that amount"), ("b", "把两个数相加", "adding the two numbers"), ("c", "索取收据", "asking for a receipt")], "a", "percent of 表示“其中的百分之……”。", "Percent of asks for that portion of the amount."),
            _q("l3-bill-3", "claim_limit", "做对这道练习说明什么？", "What does a correct answer on this item show?", [("a", "你完成了本平台的一道原创练习。", "You finished one original item on this platform."), ("b", "你已经达到正式考试的要求。", "You have met an official exam requirement."), ("c", "本平台可以颁发考试成绩。", "This platform can issue an exam score.")], "a", "本平台不是考试机构。一道练习只说明你练过这一题。", "This platform is not a testing agency. One item only shows that you practiced it."),
        ],
    },
    {
        "id": "l4-email",
        "level": "L4",
        "minutes": 50,
        "status": "published",
        "title_zh": "给老师写一封短邮件",
        "title_en": "Write a short email to a teacher",
        "objectives_zh": ["写出邮件的称呼、目的和结束语", "使用礼貌而不夸张的英语", "区分练习邮件和真实校规"],
        "objectives_en": ["Write a greeting, a purpose, and a close", "Use polite, plain English", "Separate practice email from real school rules"],
        "explain_zh": "社区学院的老师通常通过学校邮箱沟通。一封短邮件包含：称呼、你是谁、你的请求、感谢、署名。Dear Professor Lee 比 Hi!!! 更适合第一次写信。本课不提供录取、选课或签证建议。发信前要以你自己学校的页面为准。",
        "explain_en": "Community college teachers usually use the school email system. A short email has a greeting, who you are, the request, thanks, and your name. Dear Professor Lee is a better first email than Hi!!!. This lesson does not advise on admission, registration, or visas. Check your own school page before you send mail.",
        "vocab": [
            {"en": "Dear Professor", "zh": "尊敬的教授", "example_en": "Dear Professor Lee,", "example_zh": "尊敬的 Lee 教授："},
            {"en": "I am writing to", "zh": "我写信是为了", "example_en": "I am writing to ask about the class.", "example_zh": "我写信是想询问这门课。"},
            {"en": "thank you for your time", "zh": "感谢您抽时间", "example_en": "Thank you for your time.", "example_zh": "感谢您抽时间。"},
            {"en": "sincerely", "zh": "此致", "example_en": "Sincerely, Mei", "example_zh": "此致，Mei"},
        ],
        "listening": {
            "lines": [
                {"speaker": "James", "en": "I am writing to ask about tomorrow's class.", "zh": "我写信是想询问明天的课。"},
                {"speaker": "Emma", "en": "Start with Dear Professor, and end with Sincerely and your name.", "zh": "用 Dear Professor 开头，用 Sincerely 和你的名字结尾。"},
            ]
        },
        "speaking_zh": "把邮件的第一句和最后一句读出来。",
        "speaking_en": "Read the first sentence and the last line of the email aloud.",
        "speaking_target": "Dear Professor Lee, I am writing to ask about the class.",
        "reading_zh": "Dear Professor Lee, I am Mei. I am a student in the evening class. I am writing to ask about tomorrow's reading. Thank you for your time. Sincerely, Mei",
        "reading_en": "Dear Professor Lee, I am Mei. I am a student in the evening class. I am writing to ask about tomorrow's reading. Thank you for your time. Sincerely, Mei",
        "reading_gloss_zh": "尊敬的 Lee 教授：我是 Mei，晚间班的学生。我写信是想询问明天的阅读。感谢您抽时间。此致，Mei",
        "math": None,
        "writing_zh": "按这个结构写四行：称呼、自我介绍、一个请求、结束语和名字。不要写真实学号或密码。",
        "writing_en": "Write four lines: greeting, who you are, one request, close and name. Do not write a real student ID or password.",
        "review_zh": "检查邮件里有没有学校页面没说的承诺。没有就删掉。",
        "review_en": "Check that the email makes no promise your school page did not make. Delete any that appear.",
        "quiz": [
            _q("l4-em-1", "email", "第一次给老师写信，哪一个开头更合适？", "Which opening is better for a first email to a teacher?", [("a", "Dear Professor Lee,", "Dear Professor Lee,"), ("b", "Hey!!!", "Hey!!!"), ("c", "Give me the answer.", "Give me the answer.")], "a", "称呼加姓氏，语气清楚、礼貌。", "The title plus the name is clear and polite."),
            _q("l4-em-2", "email", "I am writing to 的作用是？", "What is the job of I am writing to?", [("a", "说出写信目的", "to state the purpose"), ("b", "索要收据", "to ask for a receipt"), ("c", "计算百分比", "to compute a percent")], "a", "这是引出请求的固定说法。", "This phrase introduces the request."),
            _q("l4-em-3", "boundary", "这封练习邮件不能代替什么？", "What can this practice email not replace?", [("a", "你自己学校公布的联系规则", "the contact rules published by your own school"), ("b", "一句问候", "a greeting"), ("c", "你的名字", "your name")], "a", "校规、录取和签证要以学校和官方机构的页面为准。", "School rules, admission, and visas follow your school and the relevant official pages."),
        ],
    },
]


def _outline(day: int, week: int, title_zh: str, title_en: str, focus_zh: str, focus_en: str) -> dict:
    return {
        "day": day,
        "week": week,
        "lesson_id": None,
        "status": "outline",
        "title_zh": title_zh,
        "title_en": title_en,
        "focus_zh": focus_zh,
        "focus_en": focus_en,
    }


def _linked(day: int, week: int, lesson_id: str) -> dict:
    lesson = next(item for item in LESSONS if item["id"] == lesson_id)
    return {
        "day": day,
        "week": week,
        "lesson_id": lesson_id,
        "status": "published",
        "title_zh": lesson["title_zh"],
        "title_en": lesson["title_en"],
        "focus_zh": lesson["objectives_zh"][0],
        "focus_en": lesson["objectives_en"][0],
    }


SYLLABUS: list[dict] = [
    _linked(1, 1, "l0-hello"),
    _linked(2, 1, "l0-operations"),
    _outline(3, 1, "字母与发音复习", "Letter sounds review", "只标出你还不稳的字母音。", "Mark only the letter sounds that are still unstable."),
    _outline(4, 1, "时间与日期", "Time and dates", "说出今天星期几和现在的小时。", "Say the weekday and the hour."),
    _outline(5, 1, "自我介绍", "Introduce yourself", "名字、城市、一个爱好。", "Name, city, and one interest."),
    _outline(6, 1, "数字复习", "Number review", "把 1 到 20 和价钱连起来。", "Connect 1–20 with prices."),
    _outline(7, 1, "第一周回顾", "Week 1 review", "只复习错题，不新增大纲。", "Review mistakes only."),
    _linked(8, 2, "l1-coffee"),
    _outline(9, 2, "超市", "At the supermarket", "询问价格和位置。", "Ask for a price and a location."),
    _outline(10, 2, "租房词汇", "Renting words", "房租、押金、看房。只记词汇，不提供法律建议。", "Rent, deposit, viewing. Vocabulary only, not legal advice."),
    _outline(11, 2, "医院挂号", "At a clinic", "姓名、出生日期、哪里不舒服。", "Name, date of birth, and what hurts."),
    _linked(12, 2, "l2-fractions"),
    _linked(13, 2, "l2-reading"),
    _outline(14, 2, "第二周回顾", "Week 2 review", "复述点咖啡，并重做百分数错题。", "Retell the coffee order and redo percent mistakes."),
    _outline(15, 3, "基础写作", "Basic writing", "写五句关于一天的英文。", "Write five English sentences about your day."),
    _outline(16, 3, "基础代数语言", "Basic algebra language", "认识 x 和 equals。不引入考试题型。", "Meet x and equals. No exam item types."),
    _outline(17, 3, "工作用词", "Job words", "申请、班次、经理。", "Application, shift, manager."),
    _outline(18, 3, "银行柜台", "At a bank counter", "存款和身份证件词汇。不记录真实账号。", "Deposit and ID words. Do not enter a real account number."),
    _outline(19, 3, "DMV 词汇", "DMV words", "预约、证件、地址。不提供办证步骤。", "Appointment, ID, address. No licensing procedure."),
    _outline(20, 3, "科学词入门", "First science words", "observe, result, because。", "observe, result, because."),
    _outline(21, 3, "第三周回顾", "Week 3 review", "把写作和代数语言放进错题本。", "Put writing and algebra language into the mistake list."),
    _linked(22, 4, "l3-math-bill"),
    _outline(23, 4, "学术词汇", "Academic words", "however, for example, result。", "however, for example, result."),
    _linked(24, 4, "l4-email"),
    _outline(25, 4, "科学短文", "Science reading", "读一段因果说明。正文尚未发布。", "Read a cause-and-effect note. Body not published."),
    _outline(26, 4, "社会研究词汇", "Social studies words", "map, law, community。", "map, law, community."),
    _outline(27, 4, "注册词汇", "Registration words", "term, course, advisor。不以任何学校课表为准。", "term, course, advisor. Not a campus catalog."),
    _outline(28, 4, "职业培训词汇", "Career-training words", "certificate, shift, safety。不承诺证书。", "certificate, shift, safety. No certificate is promised."),
    _outline(29, 4, "错题日", "Mistake day", "只处理错题本。", "Work only from the mistake list."),
    _outline(30, 4, "阶段反思", "Stage reflection", "写下你能做的三件事。三十天不代表可以通过正式考试。", "Write three things you can do. Thirty days does not mean you can pass an official exam."),
]


PLACEMENT_ESL: list[dict] = [
    _q("esl-1", "greeting", "想礼貌地说“你好”，选哪一句？", "Which line is a polite hello?", [("a", "Hello.", "Hello."), ("b", "Receipt minus.", "Receipt minus."), ("c", "Percent bill.", "Percent bill.")], "a", "Hello 是问候。", "Hello is a greeting."),
    _q("esl-2", "numbers", "five 是？", "What is five?", [("a", "4", "4"), ("b", "5", "5"), ("c", "9", "9")], "b", "five 是 5。", "Five is 5."),
    _q("esl-3", "survival", "点一杯中杯热咖啡，哪句最好？", "Which is the best medium hot coffee order?", [("a", "Could I have a medium hot coffee, please?", "Could I have a medium hot coffee, please?"), ("b", "Coffee me hot medium.", "Coffee me hot medium."), ("c", "I are coffee.", "I are coffee.")], "a", "Could I have… please 是完整的礼貌请求。", "Could I have… please is a complete polite request."),
    _q("esl-4", "grammar", "哪一句是正确的？", "Which sentence is correct?", [("a", "She is a student.", "She is a student."), ("b", "She are a student.", "She are a student."), ("c", "She be student the.", "She be student the.")], "a", "she 搭配 is。", "She takes is."),
    _q("esl-5", "reading", "I work in the day, so I need an evening class. so 表示？", "In this sentence, what does so show?", [("a", "结果", "a result"), ("b", "收据", "a receipt"), ("c", "一个名字", "a name")], "a", "so 连接原因和结果。", "So links a reason to a result."),
    _q("esl-6", "email", "邮件里引出目的的短语是？", "Which phrase introduces the purpose of an email?", [("a", "I am writing to", "I am writing to"), ("b", "One half of", "One half of"), ("c", "Have a good day only at the start", "Have a good day only at the start")], "a", "I am writing to 用来说明目的。", "I am writing to states the purpose."),
    _q("esl-7", "academic", "however 最接近？", "However is closest to?", [("a", "但是", "but"), ("b", "因为所以一定", "therefore always"), ("c", "加号", "plus")], "a", "however 表示转折，接近“但是”。", "However marks a contrast, close to but."),
    _q("esl-8", "inference", "A schedule is not a promise of a job. 这句话要我们注意什么？", "What should we notice in that sentence?", [("a", "课表不等于工作承诺。", "A schedule is not a job promise."), ("b", "课表就是工作合同。", "A schedule is a job contract."), ("c", "这句话在计算账单。", "The sentence computes a bill.")], "a", "not a promise 明确否定了承诺。", "Not a promise explicitly rejects that promise."),
]

PLACEMENT_MATH: list[dict] = [
    _q("math-1", "arithmetic", "8+5 等于？", "What is 8+5?", [("a", "12", "12"), ("b", "13", "13"), ("c", "15", "15")], "b", "八加五等于十三。", "Eight plus five equals thirteen."),
    _q("math-2", "arithmetic", "20-6 等于？", "What is 20-6?", [("a", "14", "14"), ("b", "16", "16"), ("c", "26", "26")], "a", "二十减六等于十四。", "Twenty minus six equals fourteen."),
    _q("math-3", "arithmetic", "4×3 等于？", "What is 4 times 3?", [("a", "7", "7"), ("b", "12", "12"), ("c", "43", "43")], "b", "四乘三等于十二。", "Four times three equals twelve."),
    _q("math-4", "fractions", "1/2 of 10 等于？", "What is 1/2 of 10?", [("a", "2", "2"), ("b", "5", "5"), ("c", "10", "10")], "b", "一半是 5。", "Half of 10 is 5."),
    _q("math-5", "percent", "10% of 50 等于？", "What is 10% of 50?", [("a", "5", "5"), ("b", "10", "10"), ("c", "50", "50")], "a", "十分之一是 5。", "One tenth is 5."),
    _q("math-6", "pre_algebra", "如果 x+3=7，x 等于？", "If x+3=7, what is x?", [("a", "3", "3"), ("b", "4", "4"), ("c", "10", "10")], "b", "两边同时减去 3，x=4。这是内部练习，不是正式考试题。", "Subtract 3 from both sides. x=4. This is internal practice, not an official exam item."),
]


def esl_band(score: int) -> str:
    if score <= 2:
        return "L0"
    if score <= 5:
        return "L1"
    return "L2"


def math_band(score: int) -> str:
    if score <= 2:
        return "arithmetic"
    if score <= 4:
        return "fraction_percent"
    return "pre_algebra"


def suggest_track(esl_level: str | None, math_level: str | None) -> str:
    if esl_level == "L0":
        return "foundations"
    if esl_level == "L1":
        return "survival"
    if esl_level == "L2" and math_level == "pre_algebra":
        return "ged_prep"
    if esl_level == "L2":
        return "academic"
    return "survival"


def lesson_by_id(lesson_id: str) -> dict | None:
    return next((item for item in LESSONS if item["id"] == lesson_id), None)


def published_lessons() -> list[dict]:
    return [item for item in LESSONS if item["status"] == "published"]


def lessons_for_track(track: str) -> list[dict]:
    levels = set(TRACKS.get(track, TRACKS["survival"])["levels"])
    return [item for item in published_lessons() if item["level"] in levels]


def item_index() -> dict[str, tuple[dict, dict]]:
    found: dict[str, tuple[dict, dict]] = {}
    pools = [("lesson", lesson, lesson["quiz"]) for lesson in LESSONS]
    pools.append(("esl", {"id": "placement-esl"}, PLACEMENT_ESL))
    pools.append(("math", {"id": "placement-math"}, PLACEMENT_MATH))
    for _kind, owner, questions in pools:
        for question in questions:
            found[question["id"]] = (owner, question)
    return found


def validate_curriculum() -> list[str]:
    errors: list[str] = []
    ids = [lesson["id"] for lesson in LESSONS]
    if len(ids) != len(set(ids)):
        errors.append("duplicate lesson id")
    if len(SYLLABUS) != 30:
        errors.append("syllabus must have 30 days")
    if [row["day"] for row in SYLLABUS] != list(range(1, 31)):
        errors.append("syllabus days must be 1..30")
    questions = item_index()
    if len(questions) != len({qid for qid in questions}):
        errors.append("duplicate question id")
    for qid, (_owner, question) in questions.items():
        choice_ids = {choice["id"] for choice in question["choices"]}
        if question["answer"] not in choice_ids:
            errors.append(f"answer missing for {qid}")
        blob = " ".join(
            [
                question["prompt_zh"],
                question["prompt_en"],
                question["explain_zh"],
                question["explain_en"],
            ]
        ).lower()
        for phrase in FORBIDDEN_PHRASES:
            if phrase in blob:
                errors.append(f"forbidden phrase in {qid}: {phrase}")
    for lesson in LESSONS:
        blob = " ".join(
            [
                lesson["title_zh"],
                lesson["title_en"],
                lesson["explain_zh"],
                lesson["explain_en"],
                lesson["reading_zh"],
                lesson["reading_en"],
            ]
        ).lower()
        for phrase in FORBIDDEN_PHRASES:
            if phrase in blob:
                errors.append(f"forbidden phrase in {lesson['id']}: {phrase}")
        if not lesson["title_zh"] or not lesson["title_en"]:
            errors.append(f"missing title {lesson['id']}")
    for row in SYLLABUS:
        if row["lesson_id"] and lesson_by_id(row["lesson_id"]) is None:
            errors.append(f"syllabus missing lesson {row['lesson_id']}")
    return errors
