# 张子维 · MV 管线与频道配置

> **国语独立频道** · OAuth 占用原 Real NYC Shorts 槽位（`token_shorts.json`）  
> **MV 素材逻辑** 与 StateVerge Music（Fiona-SV）相同 — NYC cinematic 16:9，非 Shorts 竖屏

---

## 三频道架构

| 频道 | OAuth | 内容 | 语言 |
|------|-------|------|------|
| StateVerge NYC | `token.json` | 长视频 ambient | EN |
| **StateVerge Music** | `token_music.json` | Fiona-SV / James-SV MV | EN |
| **国语音乐** | `token_shorts.json` | 张子维国语原创 MV | 中文 |
| ~~Real NYC Shorts~~ | （已占用） | 停用 | — |

频道 ID：`UCPMR3ZdvTRb0BcJBTH1Olzg`（原 Shorts 频道，待 YouTube 侧改名为张子维）

---

## MV 素材逻辑（与 Music 频道一致）

1. **画幅**：16:9 电影感横屏（禁止 Shorts 竖屏裁切）
2. **素材池**：与 Music MV 相同 NYC 实拍
   - `/Volumes/SV_CACHE/ferry`（根目录 flat scan）
3. **成片目录**：
   - Music：`/Volumes/SV_CACHE/renders/stateverge_music_mvs/`
   - 张子维：`/Volumes/SV_CACHE/renders/zhang_ziwei_mvs/`
4. **选型规则**：`config/zhang_ziwei_mv_scene_rules.json`（按三时代映射素材标签）

### 时代 → 素材（速查）

| 时代 | 主素材 |
|------|--------|
| 第一时代 | NYC 地铁 · PATH · Ferry · 通勤 |
| 第二时代 | Hoboken · Hudson · 曼哈顿黄昏 |
| 第三时代 | 日出 · 海边 · 公路 · Hawaii |

### 查询单曲素材计划

```bash
python3 scripts/nyc_auto/zhang_ziwei_mv_materials.py --title "望北高架" --era 第一时代 --scan
```

---

## 工作流

```
Suno 音频（zhang_ziwei_album_01.json）
    ↓
MV 选材（zhang_ziwei_mv_materials.py · 同 Music 逻辑）
    ↓
渲染 + 烧制歌名/歌词（render_zhang_ziwei_mv.py · faster-whisper ASR 同步）
    ↓
成片 mp4 → /Volumes/SV_CACHE/renders/zhang_ziwei_mvs/ziwei_{歌名}_final.mp4
    ↓
上传（youtube_upload_direct_zhang_ziwei.py · token_shorts.json）
```

### 渲染（上传版必带字幕）

上传版须烧制 **歌名**（片头 6s）与 **歌词**（faster-whisper 语音识别时间轴对齐，不用均分假轴）。

```bash
.venv-youtube/bin/python scripts/nyc_auto/render_zhang_ziwei_mv.py \
  --title "望北高架" --track 1
```

产物：
- `ziwei_{slug}_composed.mp4` — 无字幕底片
- `ziwei_{slug}_final.mp4` — **上传用**（歌名 + ASR 同步歌词）
- `_work_{slug}/lyric_cues.json` — 时间轴可复查

### 上传示例

```bash
python3 scripts/nyc_auto/youtube_upload_direct_zhang_ziwei.py \
  --video "/Volumes/SV_CACHE/renders/zhang_ziwei_mvs/ziwei_望北高架_final.mp4" \
  --title "张子维 — 《望北高架》| 国语音乐" \
  --description "《望北高架》— 张子维 原创歌曲 · 第一时代 · NYC 电影感 MV · 国语音乐" \
  --privacy unlisted
```

### 标题格式

```
张子维 — 《歌名》| 国语音乐
```

---

## 频道初始化（一次性）

1. **确认 OAuth 频道**（改名后应含「张子维」）：
   ```bash
   python3 scripts/nyc_auto/confirm_zhang_ziwei_channel.py
   ```

2. **重新授权**（若 invalid_grant）：
   ```bash
   python3 scripts/nyc_auto/youtube_auth_zhang_ziwei.py
   ```

3. **应用频道资料**（标题/描述/头像，需 MUSIC_SCOPES）：
   ```bash
   python3 scripts/nyc_auto/rebrand_zhang_ziwei_channel.py --dry-run
   python3 scripts/nyc_auto/rebrand_zhang_ziwei_channel.py --apply
   ```

---

## Shorts 停用说明

- `assert_shorts_upload_context` 一律返回 `shorts_channel_repurposed`
- `auto_publish_queue_shorts` / `shorts_cut_upload_job` 上传 Shorts 将被 channel guard 拦截
- 长频道（`token.json`）仍可发 Short 格式到 NYC 主频道（见 `youtube_upload_direct_nyc_shorts.py`）

---

## 相关文件

| 文件 | 用途 |
|------|------|
| `config/stateverge_zhang_ziwei_channel_profile.json` | YouTube 频道文案 |
| `data/youtube/zhang_ziwei_channel.json` | 频道注册表 |
| `config/zhang_ziwei_mv_scene_rules.json` | MV 素材映射 |
