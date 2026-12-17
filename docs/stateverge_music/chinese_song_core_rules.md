# STATEVERGE MUSIC — 华语歌曲生成核心规则

> 品牌层规范 · 适用于中文线（张子维 Ziwei Zhang）及未来华语艺人  
> 艺人层补充：`zhang_ziwei/lyrics_style_guide.md` · 宇宙设定：`zhang_ziwei/zhang_ziwei_universe.md`

---

## 核心定位

**2000 年代华语黄金时代质感。**

城市民谣 + 华语流行 + 励志抒情。

歌曲必须具备：

- 真实感
- 故事感
- 画面感
- 记忆点
- 可传唱性

避免网络神曲风格。

避免短视频洗脑口水歌风格。

---

## 核心主题

**优先：**

- 城市
- 夜晚
- 灯火
- 漂泊
- 成长
- 希望
- 归途
- 时间
- 梦想
- 坚持
- 人生阶段

**次优先：**

- 青春
- 回忆
- 雨夜
- 海边
- 公路
- 列车
- 渡轮
- 日出
- 黄昏

---

## 高频意象库

**城市类：**

- 路灯
- 高架桥
- 地铁
- 车窗
- 天桥
- 街角
- 霓虹灯
- 凌晨街道

**交通类：**

- 末班车
- 列车
- 公路
- 渡轮
- 码头

**自然类：**

- 海风
- 雨
- 云层
- 晨光
- 星光
- 日出
- 黄昏

**人生类：**

- 行李箱
- 老照片
- 信件
- 长椅
- 旧地图

---

## 情绪方向

**允许：**

- 温暖
- 怀念
- 希望
- 坚持
- 释怀
- 平静
- 成长

**避免：**

- 愤怒
- 仇恨
- 抱怨
- 负能量宣泄
- 极端悲观

---

## 歌词语言

**要求：**

- 简单
- 自然
- 易懂

像人与人之间说话。

不要像写论文。

不要堆砌文学辞藻。

---

## 歌词结构（标准）

```
Verse 1
Pre-Chorus
Chorus
Verse 2
Pre-Chorus
Chorus
Bridge
Final Chorus
Outro
```

Suno 标签写法：`[Verse 1]` `[Pre-Chorus]` `[Chorus]` `[Verse 2]` `[Bridge]` `[Outro]`

Intro 可选，放在 `[Verse 1]` 之前。

---

## 副歌规则

副歌必须：

- **一句话能概括整首歌**
- **8 秒内让人记住**

**示例（虚构歌名《总会到达》）：**

副歌核心：

```
总会到达
别害怕
路再远也会有回答
```

生成流程：**先写副歌核心 hook → 再写全词。**

---

## 编曲元素

**基础配置：**

- 钢琴
- 木吉他
- 真实鼓组
- 贝斯
- 弦乐铺底

**可选：**

- 电吉他
- 口琴
- Pad
- 环境音（城市声 / 风声 / 海浪 / 列车）

---

## BPM 范围

| 风格 | BPM |
|------|-----|
| 城市民谣 | 72–92 |
| 励志流行 | 90–110 |
| 轻摇滚 | 105–125 |
| 夜晚城市感 | 80–100 |

张子维三时代默认倾向见 `zhang_ziwei_universe.md` §五；超出上表需注明子风格。

---

## 人声要求

**男声（张子维）：**

- 成熟
- 温暖
- 克制

**女声（未来华语线）：**

- 温柔
- 坚定
- 干净

**禁止：**

- 尖锐喊唱
- 夸张转音
- 炫技高音

Suno 标识：`Ziwei Zhang brand male vocal`（男声线）

---

## 视频素材匹配

与 **StateVerge Music** 相同 NYC cinematic 素材池；张子维走**国语音乐**独立频道（`token_shorts.json`）。

| 素材 | 情绪 / 主题 |
|------|-------------|
| 纽约夜景 | 成长 · 梦想 · 漂泊 |
| 渡轮 | 离别 · 归途 · 等待 |
| 公路 | 坚持 · 自由 · 未来 |
| 海边 | 希望 · 治愈 · 释怀 |
| 雨夜城市 | 回忆 · 思念 · 人生感悟 |

选型脚本：`scripts/nyc_auto/zhang_ziwei_mv_materials.py`  
成片目录：`/Volumes/SV_CACHE/renders/zhang_ziwei_mvs/`  
完整管线：`zhang_ziwei/MV_PIPELINE.md`

---

## 禁用词

```
宝贝
亲爱的
老公
老婆
为你疯狂
爱到天荒地老
全世界只剩下你
撕心裂肺
非你不可
网络流行语
短视频热梗
土味情话
霸总文学
```

**写法替代：** 用物件与场景写情感，不用直接告白口号。见 `zhang_ziwei/lyrics_style_guide.md` · 张子维歌词禁令。

---

## Suno Style Prompt 模板

**通用（可改 BPM / 子风格）：**

```
2000s Chinese pop ballad, emotional male vocal, warm storytelling voice, city lights atmosphere, piano, acoustic guitar, live drums, cinematic strings, nostalgic urban mood, memorable chorus, realistic production, uplifting and hopeful, 92 BPM
```

**张子维品牌追加：**

```
Ziwei Zhang brand male vocal, warm baritone, restrained emotional chorus, no vocal showoff, original fictional artist, StateVerge Music, unique melody and lyrics for this song only
```

---

## 最终目标

听众听到歌曲时应该想到：

- 夜晚的城市灯火
- 回家的路
- 海边吹来的风
- 人生还在继续
- 希望始终存在

---

## 相关文档

| 文件 | 用途 |
|------|------|
| `zhang_ziwei/zhang_ziwei_universe.md` | 三时代 · 人物 · MV 素材池 |
| `zhang_ziwei/lyrics_style_guide.md` | 张子维歌词细则 · 禁令 · 自检 |
| `zhang_ziwei/song_prompt_template.md` | 单首生成工作流 |
| `zhang_ziwei/suno_prompt_examples.md` | Suno 示例库 |
| `zhang_ziwei/titles_100.md` | 歌名池 |

---

## 版本记录

| 版本 | 日期 | 说明 |
|------|------|------|
| v1.0 | 2026-06-09 | 品牌层华语核心规则初版 |
