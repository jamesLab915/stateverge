# StateVerge Music — 文档索引

## 品牌层

| 文档 | 说明 |
|------|------|
| [`chinese_song_core_rules.md`](chinese_song_core_rules.md) | **华语歌曲生成核心规则**（主题 · 意象 · 结构 · BPM · 禁用词 · Suno 模板） |

## YouTube 频道

| 频道 | OAuth | 语言 |
|------|-------|------|
| StateVerge Music | `token_music.json` | EN · Fiona-SV |
| **国语音乐** | `token_shorts.json`（占用原 Shorts 槽位） | 中文 · 张子维 MV |

## 中文线 · 张子维 Ziwei Zhang

| 文档 | 说明 |
|------|------|
| [`zhang_ziwei/zhang_ziwei_universe.md`](zhang_ziwei/zhang_ziwei_universe.md) | 音乐宇宙 · 三时代 · 品牌架构 |
| [`zhang_ziwei/lyrics_style_guide.md`](zhang_ziwei/lyrics_style_guide.md) | 歌词风格指南（艺人层补充） |
| [`zhang_ziwei/song_prompt_template.md`](zhang_ziwei/song_prompt_template.md) | 单首歌曲生成模板 |
| [`zhang_ziwei/titles_100.md`](zhang_ziwei/titles_100.md) | 100 个原创歌名 |
| [`zhang_ziwei/suno_prompt_examples.md`](zhang_ziwei/suno_prompt_examples.md) | Suno 提示词示例 |
| [`zhang_ziwei/album_01_sanchongdaiji/`](zhang_ziwei/album_01_sanchongdaiji/) | 首张专辑《三时代纪》12 首 |
| [`zhang_ziwei/MV_PIPELINE.md`](zhang_ziwei/MV_PIPELINE.md) | MV 素材 · 上传 · 频道配置 |

## 英文线

Fiona-SV · Worship / Inspirational — 见 `scripts/suno/stateverge_vocal_albums.json`

## 生成命令

```bash
# 张子维 Album 01
cd scripts/suno && ./generate_zhang_ziwei_album_01.sh
```
