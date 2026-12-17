# STATEVERGE ACADEMY 实施方案

日期：2026-11-17  
状态：第一阶段 MVP 已在隔离目录实现。未调用付费 API，未扫描本机素材。

## 产品

面向中文母语成年人的美国双语学习站。路径是：

中文基础 → ESL → GED 预备练习 → 社区大学预备 → 职业培训词汇

内部阶段叫 Level 0–4。它们不是 ELP 等级，也不是 GED 成绩等级。本站不是 GED Testing Service，不颁发成绩，不预测考试。30 天大纲不表示可以通过考试。

教学顺序：先用中文理解，再中英对照，最后增加英语阅读和口语自说。

## 边界

- 不扫描、不引用本机视频、音乐、DJI 素材或现有频道队列。
- 不读取项目 `.env`，不主动发现 API 密钥。
- Grok、OpenAI、Claude 都没有客户端。就算设置 `ACADEMY_ALLOW_PAID_API=1`，也只返回「未实现」，不会发请求。
- 提问原文不入库，只记录模式和字数。
- 视频厂牌 REAL LIFE ENGLISH USA 只保存角色说明和规格。`batch_allowed` 为 false，没有测试片。
- 来源库只保存公开入口网址。记录日期是 2026-11-17，类型是 `recorded_not_fetched`：没有下载页面，没有写入分数、题量或时限。
- 练习题全部原创。大纲日没有课文正文，页面上标明「大纲」。

## 来源库

表 `sources` 在第一次启动时写入。字段：官方名称、网址、发布机构、日期类型、记录日期、适用范围、对应的内部级别、使用限制。

当前入口：

| 来源 | 网址 | 对应内部级别 |
|---|---|---|
| LINCS | https://lincs.ed.gov/ | L0–L2 |
| College and Career Readiness Standards for Adult Education | https://lincs.ed.gov/publications/pdf/CCRStandardsAdultEd.pdf | L2–L4 |
| English Language Proficiency Standards for Adult Education | https://lincs.ed.gov/publications/pdf/elp-standards-adult-ed.pdf | L0–L2 |
| GED Testing Service | https://ged.com/ | L3 |
| USA Learns | https://www.usalearns.org/ | L0–L2 |
| U.S. Department of Education | https://www.ed.gov/ | L4 |

这些 PDF 和网页正文都没有被复制进课程。

## 已发布课文

| ID | 内部级别 | 内容 |
|---|---|---|
| l0-hello | L0 | 打招呼、数字 1–10 |
| l0-operations | L0 | 四则运算英语 |
| l1-coffee | L1 | 点咖啡：问候、冷热、杯型、付款、收据、告别。文字场景，James / Emma |
| l2-fractions | L2 | 分数、百分比和数学英语 |
| l2-reading | L2 | 社区学院英语课短文 |
| l3-math-bill | L3 | 原创账单百分数应用题，并写明做对不等于达到正式考试要求 |
| l4-email | L4 | 给老师的短邮件 |

30 天大纲里，上面 7 天有正文，其余 23 天只有目标和「尚未发布」。

## 学生可以做的事

1. 注册和登录。密码用 PBKDF2-HMAC-SHA256，200,000 次。库里不存明文。
2. ESL 分班练习，结果只可能是内部 L0、L1 或 L2。
3. 数学基础练习，结果是算术、分数百分比或一元一步方程。页面写明不是官方等级。
4. 修改每周天数、每天分钟、目标路径和目标日期。未完成的安排会重排，已完成的课保留。
5. 每周天数按星期几计算：1 天是每周一，5 天是周一到周五，7 天是每天。
6. 每天时间短于课文建议时长时，计划标成需要拆开或加时，不偷偷改学生的设定。
7. 词汇卡、听力文本、口语自说、阅读、数学说明、测验、答案解析。
8. 错题本。答错会打开错题；学生可以在看过解析后标成已复习。
9. 每日记录和正确率。同一题型至少两次、正确率低于 70% 才算薄弱点。
10. 课文教练。只解释已发布词汇和复习步骤。

听力没有音频。口语和写作只记「我做过」，不打分，也不生成声音。

## 运行

只监听本机。

```bash
cd /Users/ziweizhang/StateVerge
ACADEMY_HOST=127.0.0.1 ACADEMY_PORT=8787 .venv/bin/python3 -m academy
```

地址：http://127.0.0.1:8787/  
健康检查：http://127.0.0.1:8787/healthz

数据文件：

- `academy/var/academy.sqlite`
- `academy/var/session.key`

两者已加入 `.gitignore`。停止生成式回答可以建一个空文件 `academy/var/AI_STOP`，或设置 `ACADEMY_AI_ENABLED=0`。课文教练仍可用，但会标明模型已停止。

测试：

```bash
cd /Users/ziweizhang/StateVerge
.venv/bin/python3 -m unittest academy.tests.test_academy -v
```

## 2026-11-17 测试结果

命令：`.venv/bin/python3 -m unittest academy.tests.test_academy -v`  
结果：8 项全部通过，耗时 0.302 秒。

覆盖：课程与来源约束、中文默认和英文切换、隔离目录不引用本机生产路径、注册后密码不明文、计划重排、测验错题与进度、教练不发网络请求、付费开关打开时仍然不发送、学习日按星期计算。

当前环境没有安装 pytest，所以用标准库 unittest。表单解析也不依赖 `python-multipart`。

## 尚未做

这些都还没有开始，不能算完成：

- Grok / xAI、OpenAI、Claude 的真实调用、费用记账和模型路由。需要单独的预算授权后才能做。
- 任务队列、失败重试、人工审批流、紧急停止以外的运维代理。
- 真人视频、口型、配音和 30–60 秒测试片。未批准，不批量制作。
- YouTube 与 X 发布。本阶段没有发布代码。
- 30 天里其余 23 天的课文正文。
- GED 四科完整课程、社区大学课表、职业培训证书。正式考试规则在核实并记录来源之前不会写入。
- 听力音频、口语自动评分。
- 生产环境部署、备份审批和对外域名。

## 之后的顺序

1. 先把已发布的 7 课给真实学习者试用，根据错题补大纲日的正文。
2. 只有在明确授权付费调用之后，才把课文教练换成 Grok，并加上配额、日志和人工审批。
3. 视频只先做一条 30–60 秒测试，确认 James 和 Emma 的一致性后再谈正片。
4. 发布默认不公开。要接到现有频道之前，必须单独批准，并且不改现有频道规则。
