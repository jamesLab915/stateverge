# video-agent

本地运行的开源视频自动剪辑 Agent。基于 Python、FFmpeg、PySceneDetect、Auto-Editor（可选）和 faster-whisper。

## 功能概览

| 命令 | 说明 |
|------|------|
| **scan** | 扫描 `input/` 注册到数据库 |
| **analyze** | 元数据、场景、静音、字幕、剪辑计划 |
| **enqueue** | 根据横竖屏生成批量任务 JSON |
| **run-queue** | 逐个处理 `queue/pending/` 任务 |
| **registry** | 查看生产注册表（已渲染记录） |
| **clean-cache** | 清理 `cache/render_intermediate/` 和 `cache/music_bed/` |
| **music** | 仅生成音乐床 |
| **render-long-music** | 长视频：裁剪 → 音乐 → 标题 |
| **render-shorts** | 竖屏 Shorts |
| **all** | 完整批量流水线 |

支持全局 `--force`：忽略注册表跳过逻辑，生成带时间戳的新输出（**永不覆盖**已有 `output/` 文件）。

## 推荐批量流程

```bash
# 1. 放入素材
cp /path/to/videos/*.mp4 input/
cp /path/to/tracks/*.mp3 music/

# 2. 批量生产
python main.py scan
python main.py analyze
python main.py enqueue
python main.py run-queue
```

一键执行（等价于上述全流程）：

```bash
python main.py all
```

强制重新渲染（不覆盖旧成品，写入新时间戳文件）：

```bash
python main.py all --force
```

## 目录结构

```
video-agent/
├── input/                  # 待处理视频
├── music/                  # 背景音乐库
├── output/
│   ├── long/               # 横屏成品
│   └── shorts/             # 竖屏成品
├── queue/
│   ├── pending/            # 待渲染任务 JSON
│   ├── rendering/          # 进行中
│   ├── done/               # 已完成
│   └── failed/             # 失败
├── cache/
│   ├── music_bed/          # 音乐床（可 clean-cache 清理）
│   └── render_intermediate/
├── review/                 # 质量报告
├── logs/                   # agent.log、error.log
├── db/
│   ├── media_index.db
│   └── production_registry.db
└── agents/
```

## 批量队列

### enqueue 规则

扫描 `input/`，按方向自动分派：

| 视频方向 | 任务类型 `type` |
|----------|-----------------|
| 横屏 | `long_music` |
| 竖屏 | `shorts` |

每个任务写入 `queue/pending/{hash}_{type}.json`：

```json
{
  "source_path": "/path/to/input/video.mp4",
  "source_hash": "12345678:1717000000.000000:abc...",
  "type": "long_music",
  "title": "Untitled Video",
  "created_at": "2026-06-01T12:00:00+00:00",
  "status": "pending"
}
```

**跳过条件**（默认）：
- 生产注册表已有同 `source_hash` + `type` 的成功记录且输出文件存在
- 已有 `pending` / `rendering` 中的相同任务

`python main.py enqueue --force` 可忽略注册表重新入队。

### run-queue 规则

1. 读取 `queue/pending/*.json`（按文件名排序）
2. 移到 `queue/rendering/`
3. 执行渲染（`long_music` 或 `shorts`）
4. 成功 → `queue/done/`，写入注册表
5. 失败 → `queue/failed/`，写 `logs/error.log`，**继续下一个任务**

## 生产注册表（registry）

`db/production_registry.db` 记录：

| 字段 | 说明 |
|------|------|
| source_path | 原始视频路径 |
| source_hash | 快速指纹（见下） |
| output_path | 成品路径 |
| output_type | `long_music` / `shorts` / `long` |
| rendered_at | 渲染时间 |
| status | `success` / `failed` |
| error_message | 失败原因 |

查看：

```bash
python main.py registry
```

### source_hash（快速指纹）

不整文件 hash，组合三项：

1. 文件大小（bytes）
2. mtime
3. 前 10MB 的 MD5

格式：`{size}:{mtime}:{md5}`

## 安全策略

- **不覆盖** `input/` 原文件
- **不覆盖** `output/` 已有成品（跳过或 `--force` 写新时间戳文件）
- **不重复渲染** 已成功且输出仍存在的记录（注册表 + 输出文件双重检查）
- 所有异常写入 `logs/error.log`，单任务失败不影响批量

## clean-cache

只清理可再生的渲染缓存：

```bash
python main.py clean-cache
```

清理范围：
- `cache/render_intermediate/`
- `cache/music_bed/`

**不清理**：scenes.csv、字幕、数据库、output、queue。

## 音乐与标题

音乐库放 `music/`（mp3/m4a/wav/flac/aac），标题在 `config.yaml`：

```yaml
title_burn:
  text: "我的视频标题"

music:
  music_dir: music
  remove_original_audio: true
```

## 安装

```bash
brew install ffmpeg
cd video-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 日志

- `logs/agent.log` — 全流程 + **完整 FFmpeg 命令**
- `logs/error.log` — 异常堆栈

## 许可证

MIT
