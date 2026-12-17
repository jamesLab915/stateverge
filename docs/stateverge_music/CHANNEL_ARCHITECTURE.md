# StateVerge Music 频道架构

## 双线分流

| 线 | 语言 | YouTube 频道 | Token | 生产管线 |
|----|------|--------------|-------|----------|
| **StateVerge Music** | 英文 | StateVerge Music | `token_music.json` | `/Volumes/SV_CACHE/stateverge_music_channel_auto` |
| **StateVerge Music 国语** | 中文 | StateVerge Music 国语 | `token_music_zh.json` | `/Volumes/SV_CACHE/stateverge_music_zh_channel_auto` |

- **V3 内容规格** 最初面向英文 StateVerge Music；中文曲库使用 `agents/music_v3_zh/` + `stateverge_music_v3_zh_catalog.json`（300 首已生成）。
- 英文 V3 内容生成尚未接入 EN 管线（当前 EN 仍走 v2 + `stateverge_vocal_v2`）。

## 国语频道营运（与英文相同）

1. **Suno 音频** → `/Volumes/SV_BACKUP/suno/stateverge_music_v3_zh`
2. **空闲预渲染** → MV 缓冲（2 天量）
3. **定时发布** → 每日 5 首（`config.json` 可调至 10）
4. **烧制** → 歌名 + 歌词（Whisper zh）+ 中间金句（V3 quotes）

## 首次授权（你做一次即可）

```bash
cd ~/StateVerge
python3 scripts/nyc_auto/youtube_auth_music_zh.py
```

## 安装自动化

```bash
cd /Volumes/SV_CACHE/stateverge_music_zh_channel_auto
python3 install_music_mv_schedule.py --apply
python3 install_music_mv_idle_prerender.py --apply
```

## 我后续接手

- 监控缓冲：`python3 run_mv_pipeline.py --buffer-status`
- Suno 扩库：按 `stateverge_music_v3_zh_catalog.json` 生成音频
- 英文线继续独立运维，不混 token / ledger
