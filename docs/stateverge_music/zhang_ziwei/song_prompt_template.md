# 张子维 Ziwei Zhang 歌曲生成模板

> 复制本模板，填完 `[方括号]` 字段即可用于 AI 歌词生成、Suno 提示词组装、YouTube 元数据撰写。  
> 配套文档：[`chinese_song_core_rules.md`](../chinese_song_core_rules.md) · `zhang_ziwei_universe.md` · `lyrics_style_guide.md`

---

## 快速清单（生成前确认）

- [ ] 符合 [`chinese_song_core_rules.md`](../chinese_song_core_rules.md)（真实感 · 故事感 · 标准结构 · 副歌 8 秒记忆点）
- [ ] **已选定三时代之一**（见 `zhang_ziwei_universe.md` §四）
- [ ] 歌名来自 `titles_100.md` 或符合同风格的新原创名
- [ ] 主题落在该时代主题边界内
- [ ] 通过 `lyrics_style_guide.md` · 张子维歌词禁令
- [ ] 无现实歌手引用
- [ ] MV 素材对应该时代素材池
- [ ] Suno 提示词含「Ziwei Zhang brand male vocal」与 BPM

---

## 1. 歌曲基本信息

```yaml
artist: 张子维 Ziwei Zhang
label: StateVerge Music
title: "[中文歌名]"
title_en: "[可选英文副标题，用于国际观众]"
era: "[第一时代 2001-2005 | 第二时代 2006-2010 | 第三时代 2011-2015]"
era_anchor: "[可选：是否为锚点代表歌 — 望北高架 / 后来风停了 / 天快亮了 等]"
release_note: "StateVerge Music 原创虚构作品"
language: 普通话
duration_target: "3:30–4:30"
bpm: [72-92 城市民谣 | 90-110 励志流行 | 105-125 轻摇滚 | 80-100 夜晚城市感]
key: "[如 C major / A minor]"
mv_pool: "[该时代主素材：地铁/PATH/Ferry | Hoboken/Hudson/黄昏 | 日出/海边/公路/Hawaii]"
```

---

## 2. 歌曲概念（一句话）

> 用一句话说清：谁在什么时刻，面对什么，最后留下什么感觉。

**示例结构：**  
「[主人公] 在 [时间/地点]，[动作/状态]，终于 [情绪转折/领悟]。」

**本文歌曲：**  
「[填写]」

---

## 3. 主题与情绪

| 字段 | 填写 |
|------|------|
| **时代** | [第一 / 第二 / 第三] |
| 主主题 | [见该时代主题列表] |
| 副主题 | [可选] |
| 情绪曲线 | [如：平静叙事 → 压抑 → 释放 → 温暖落地] |
| 核心意象（选 2–4 个） | [如：城市灯火、最后一班车、天快亮了] |
| 推荐视频素材 | [该时代 MV 池内具体镜头] |

---

## 4. 结构大纲（标准 · 新歌必用）

```
[Intro]           可选 · 钢琴/木吉他 · [环境声]

[Verse 1]         叙事建立 · 4 行
[Pre-Chorus]      转折 · 2–4 行
[Chorus]          核心 hook · 4 行 · 8 秒内可记住

[Verse 2]         细节加深 · 4 行
[Pre-Chorus]      重复或略改
[Chorus]          重复

[Bridge]          最私密 · 2–4 行
[Chorus]          Final Chorus · 全编配
[Outro]           渐弱 · [城市声/风声/海浪/列车声]
```

### 副歌金句（先生成，再写全词）

> 副歌第一句或 hook 行，必须能独立成立，**8 秒内让人记住**。

**示例（虚构《总会到达》）：** 总会到达 / 别害怕 / 路再远也会有回答

「**[填写副歌核心句]**」

---

## 5. 歌词生成 Prompt（给 LLM）

```
你是张子维 Ziwei Zhang 的御用词作者。请为 StateVerge Music 创作一首完全原创的中文歌词。

【硬性规则】
- 遵守 StateVerge Music 华语核心规则（见 chinese_song_core_rules.md）
- 虚构作品，不得引用、模仿任何现实歌手或歌曲
- 必须具备：真实感、故事感、画面感、记忆点、可传唱性
- 必须遵守张子维歌词禁令（禁止：宝贝、亲爱的、老公、老婆、爱到天荒地老、为你疯狂、撕心裂肺、全世界只剩下你、非你不可、网络流行语、短视频热梗、土味情话、霸总文学）
- 爱/失去用物件与场景写，不用「我爱你你爱我」
- 情绪允许：温暖、怀念、希望、坚持、释怀、平静、成长
- 情绪避免：愤怒、仇恨、抱怨、负能量宣泄、极端悲观
- 男声：成熟、温暖、克制；不喊唱、不炫技转音

【标准结构】
Verse 1 → Pre-Chorus → Chorus → Verse 2 → Pre-Chorus → Chorus → Bridge → Final Chorus → Outro

【时代】
[第一时代 2001-2005 | 第二时代 2006-2010 | 第三时代 2011-2015]
时代主题：[填写]

【歌曲信息】
歌名：[歌名]
主题：[主主题]
意象：[意象 1]、[意象 2]、[意象 3]
情绪曲线：[填写]
副歌金句：[填写]
BPM：[数字]
时代感：[2000s 城市民谣 / 轻摇滚励志]

【结构】
Verse 1 / Pre-Chorus / Chorus / Verse 2 / Pre-Chorus / Chorus / Bridge / Final Chorus / Outro

【格式】
每段标注 [Verse 1] 等标签。每行一句，长度自然，不强行押韵。
Verse 每段 4 行，Chorus 4 行可重复一次。
```

---

## 6. Suno Style Prompt

**品牌通用模板（改 BPM 与子风格）：**

```
2000s Chinese pop ballad, emotional male vocal, warm storytelling voice, city lights atmosphere, piano, acoustic guitar, live drums, cinematic strings, nostalgic urban mood, memorable chorus, realistic production, uplifting and hopeful, [BPM] BPM
```

**张子维追加（必含）：**

```
Ziwei Zhang brand male vocal, warm baritone, restrained emotional chorus, no vocal showoff, original fictional artist, StateVerge Music
```

### Suno Lyrics Prompt（标准结构）

```
[Intro - optional]

[Verse 1]
（4 行）

[Pre-Chorus]
（2–4 行）

[Chorus]
（4 行 · hook 8 秒内可记住）

[Verse 2]
（4 行）

[Pre-Chorus]

[Chorus]

[Bridge]
（2–4 行）

[Chorus]

[Outro]
```

---

## 7. 编曲备注

| 段落 | 乐器 | 动态 |
|------|------|------|
| Intro | [钢琴 / 木吉他指弹] | pp |
| Verse A | [+ 低音] | p |
| Verse B | [+ 弦乐 pad / 轻鼓刷] | mp |
| Pre-Chorus | [鼓组渐入] | mf |
| Chorus | [鼓组 + 电吉他 + 合唱和声] | f |
| Bridge | [仅钢琴或吉他] | p |
| Final Chorus | [全编配] | ff → mf |
| Outro | [+ 环境声] | pp → 消失 |

**环境声选项（Outro 选一）：**  
`city night ambience` · `ocean waves` · `train passing` · `ferry horn distant` · `rain on window`

---

## 8. YouTube 发布元数据

### 标题
```
张子维 — 《[歌名]》| 国语音乐
```

### 描述（模板）
```
《[歌名]》— 张子维 原创歌曲 · 国语音乐

城市、[主题关键词]、[意象关键词]。
StateVerge Music 电影感 MV，NYC 夜景实拍。

🎵 国语音乐 · 张子维 — 虚构华语音乐宇宙
📍 StateVerge Music

#[歌名] #国语音乐 #张子维 #ZiweiZhang #原创音乐 #城市民谣 #NYC #华语歌曲
```

### 缩略图文字建议
- 主标题：歌名（中文，大字）
- 副标题：张子维
- 角标：国语音乐

---

## 9. 文件名规范

```
zhang_ziwei_[YYYYMMDD]_[歌名拼音或英文slug].mp3
zhang_ziwei_[YYYYMMDD]_[slug]_mv.mp4
```

**示例：**
```
zhang_ziwei_20260608_chengshi_denghuo.mp3
zhang_ziwei_20260608_chengshi_denghuo_mv.mp4
```

---

## 10. 生成后自检

| 检查项 | 通过 |
|--------|------|
| 已归入三时代之一 | ☐ |
| 通过张子维歌词禁令 | ☐ |
| 歌名与已有作品不重复 | ☐ |
| 无现实歌手/歌曲影射 | ☐ |
| 副歌 hook 可独立记忆 | ☐ |
| 至少 2 个宇宙意象出现 | ☐ |
| MV 素材在该时代池内 | ☐ |
| Suno 输出男中音、非炫技 | ☐ |
| 时长 3:30–4:30 或说明例外 | ☐ |
