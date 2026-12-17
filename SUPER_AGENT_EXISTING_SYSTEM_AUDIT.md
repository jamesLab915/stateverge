# SUPER_AGENT_EXISTING_SYSTEM_AUDIT

**审计日期:** 2026-08-20  
**范围:** `/Users/ziweizhang/StateVerge` + 已安装 LaunchAgents + 可访问外置卷路径  
**原则:** 只记录已验证存在的路径；未找到的明确标注「未找到，需要用户确认路径」。  
**约束:** ADDITIVE FIRST — 本审计仅为 Super Agent 叠加层做准备，不建议重写下列任一管线。

---

## 0. 核心哲学（待写入 Super Agent README，一字不改）

> DON'T PREDICT AI. MINE THE CAPABILITY FRONTIER.
> The system does not chase AI news. It discovers what newly became possible, creates agents to explore those opportunities, tests them in the real world, and evolves from the results.

---

## 1. 自动化管线清单

### 1.1 Trend Drive MV（研究 → brief → Suno → 渲染）

| 字段 | 路径 / 说明 |
|------|-------------|
| 入口 | `scripts/trend_drive/run_pipeline.py`（`plan` / `research` / `research-apply` / `gen-prompts` / `suno-generate` / `render-one` / …） |
| Agent 模块 | `agents/trend_drive/`（`youtube_research.py`, `brief_generator.py`, `style_brief.py`, `song_catalog.py`, `mv_metadata.py`, `audio_extend.py`） |
| 配置 | `config/trend_drive_mv_channel.yaml`, `config/trend_drive/youtube_research.yaml`, `config/trend_drive/youtube_ai_music_research.yaml`, `config/trend_drive/music_channel_routing.yaml`, `config/trend_drive/style_briefs/*.json` |
| 数据根 | `/Volumes/SV_BACKUP/trend_drive/`（env `STATEVERGE_TREND_DRIVE_ROOT`） |
| 研究输出 | `/Volumes/SV_BACKUP/trend_drive/research/latest_research.json`（**已验证存在**）；另有 `latest_ai_music_research.json` |
| 调度 | **未找到，需要用户确认路径** — 无专用 Trend Drive LaunchAgent |

### 1.2 Suno 生成（API / 浏览器 / PiAPI / 目录批量）

| 字段 | 路径 / 说明 |
|------|-------------|
| 主工具集 | `scripts/suno/`（`suno_api.py`, `suno_api_client.py`, `piapi_client.py`, `suno_web_auto.py`, `suno_auto_gen_dl.py`, `suno_prompt_gen.py` + 大量 generate/download shell） |
| CSV→DB 管线 | `suno_pipeline/generate.py` |
| SQLite | `suno_pipeline/data/suno.db` → 表 `songs` |
| 队列 CSV | `data/suno_queues/gothic_worship_unraveling.csv`, `data/holiday_albums/_suno_queue.csv` |
| 浏览器 profile | `data/suno_browser_profile*` |
| 调度 | `com.stateverge.music_both_suno_expand` → **仓外** `/Users/ziweizhang/StateVerge_Control_Center/runners/both_music_suno_expand.sh` |

### 1.3 Music Label Agent（AML V2.1）

| 字段 | 路径 / 说明 |
|------|-------------|
| 入口 | `scripts/music_label_agent.py`（`once` / `status` / `validate-v21` / `import-youtube` / `youtube-feedback`） |
| 核心 | `agents/music_label_agent/`（`orchestrator.py`, `strategist.py`, `discovery.py`, `evaluation.py`, `memory.py`, `youtube_experiment.py`, `learning.py`, `winner_dna.py`, `failure_dna.py`, …） |
| 配置 | `config/music_label_agent.yaml`（频道配置指向 `config/trend_drive_mv_channel.yaml`） |
| Memory | `data/music_label_agent/memory/*.jsonl`（见 §2.3） |
| Dashboard | `data/music_label_agent/dashboard.json` |
| Runs | `data/music_label_agent/runs/` |
| 调度 | **未找到** — 无 music_label_agent LaunchAgent |

### 1.4 音乐频道（EN / ZH / PD Classic / Shorts）

| 名称 | 入口 | 配置 | 调度 |
|------|------|------|------|
| Music EN / Light | `agents/music_channel.py` | `config/music_channel_config.yaml`, `config/stateverge_music_channel_profile.json`, `config/stateverge_music_en_*.json` | `com.stateverge.music_mv.autopublish` → Control Center `music_mv_daily_publish.sh`；idle prerender；SIA extra |
| Music ZH MV | Control Center runners + EN 风格包装 | `config/stateverge_music_zh_*`, `config/music_zh_title_style.json` | `com.stateverge.music_zh_mv.autopublish`；idle prerender |
| Music V2 ZH | `agents/music_v2_zh.py` | `config/stateverge_music_v2_zh.json` | **未找到** LaunchAgent |
| Music V3 ZH | `agents/music_v3_zh.py` | `config/stateverge_music_v3_zh.json` | **未找到** LaunchAgent |
| PD Classic | `scripts/music_pd/*`, `agents/music_pd_classic/` | `config/stateverge_public_domain_classic_*.json` | `com.stateverge.pd_classic_mv.autopublish` |
| Music Shorts | `scripts/music_shorts/schedule_shorts.py`, `make_short.py`, `raw_shorts.py` | shorts ledgers | `com.stateverge.music_shorts.scheduler`；`com.stateverge.raw_shorts.scheduler` |

**Music library SQLite:** `stateverge-music-library/data/music_library.db`（见 §2.1）

### 1.5 Vanishing Trades（消失的行业）

| 字段 | 路径 / 说明 |
|------|-------------|
| 入口 | `vanishing_trades/main.py` |
| Pipeline steps（代码事实） | `step1_fetch` → `step2_upscale` → `step3_script` → `step4_tts` → `step5_compose` → `step6_metadata` → `step7_upload` → `step8_visual_polish` **+** `quality_gate` / `review` / `deliver` |
| `DOCUMENTATION_DRIFT` | `TRUE` — 不以旧「11 步」强行改写 |
| 配置 | `vanishing_trades/config/settings.py` |
| DB | `vanishing_trades/vanishing_trades.db`（`episodes`, `steps`） |
| CSV | `vanishing_trades/data/asset_library/asset_library.csv` |
| 调度 | `com.stateverge.vanishing-trades.library-fill` → `vanishing_trades/scripts/ensure_library_fill.sh`（每 180s） |
| 安装 | `vanishing_trades/scripts/install_library_fill_launchd.sh` |
| Batch watch | `com.stateverge.batch_watch` — 日志轮询通知，**不是** Web UI |

**说明:** `DOCUMENTATION_DRIFT=TRUE`。代码事实 = step1–step8 + quality_gate + review + deliver。不以旧「11 步」强行改写。

### 1.6 GPS 字幕 / Geo

| 名称 | 入口 | 存储 | 调度 |
|------|------|------|------|
| Auto caption（GPS→字幕） | `scripts/auto_caption/auto_caption.py`, `extract_gps.py`, `location_knowledge.py`, `route_caption.py` | `scripts/auto_caption/knowledge.db`（`locations`, `usage_log`） | **未找到** LaunchAgent |
| Geo Understand | `python -m stateverge.geo`（`src/stateverge/geo/cli.py`） | `data/geo/db/geo_index.sqlite` | 经 autonomous：`start_stateverge_autonomous.sh geo-scan` |
| Geo 数据目录 | `data/geo/{assets,frames,routes,maps,sidecars,frame_reviews,…}` | — | — |

### 1.7 图像生成

| 名称 | 入口 | 说明 |
|------|------|------|
| Holiday images | `agents/holiday_albums/cli.py`（`image-prompts`, `thumbnails`）；`scripts/seasonal/generate_christmas_image_prompts.py`, `install_holiday_images.py` | 配置 `config/stateverge_holiday_albums_v1.json` |
| Channel art | `scripts/nyc_auto/generate_music_channel_art.py` 等 | 频道 branding 静帧 |
| Parallax（ComfyUI SD） | `parallax_pipeline/pipeline.py` | README 指向 `~/ComfyUI` |
| Anime（Flux ComfyUI） | `stateverge-anime-pipeline/` | 本地 Flux stylization |
| 图像生成专用 LaunchAgent | | **未找到** |

### 1.8 NYC 长视频 + Shorts + 学习

| 名称 | 入口 | 配置 | 调度 |
|------|------|------|------|
| NYC long daily | `scripts/nyc_auto/run_nyc_long_daily.sh` → `nyc_long_daily_build_v1.py` | `config/nyc_long_daily_v1.json` | 仓库模板 `scripts/launchd/com.stateverge.nyc_long_daily.plist`；**已安装仅 `.disabled`** — 活跃 LaunchAgent **未找到** |
| DJI SD ingest | `scripts/media/import_dji_sd_cards_to_library.py` | — | `com.stateverge.dji_sd_card_ingest` 每 60s |
| Edit learning | `scripts/nyc_auto/edit_learning_agent_v1.py` | `config/edit_learning_agent_v1.json` | `com.stateverge.edit_learning_agent` 08:00 |
| Driving value train | `scripts/nyc_auto/run_driving_value_train.sh` | `config/driving_value_engine_v1.json` | `com.stateverge.driving_value_train` 07:00 |
| Video training agent | `scripts/nyc_auto/run_video_training_agent.sh` | `config/video_training_agent_v1.json` | `com.stateverge.video_training_agent` 06:30 |
| NYC hook Shorts | `scripts/nyc_auto/nyc_hook_short.py` | — | `com.stateverge.nyc_hook_shorts.scheduler` |
| NYC long Shorts publish | `scripts/nyc_auto/auto_publish_queue_nyc_long_shorts.py` | — | `com.stateverge.nyc_long_shorts.autopublish`（活跃） |

**素材源（配置实测，与部分 workspace rule 不一致）:**

```text
config/nyc_long_daily_v1.json → source_dirs:
  /Volumes/Stateverge/MASTER_IMPORT/FROM_8TB_M2/DJI_素材库
  /Volumes/Stateverge/MASTER_IMPORT/FROM_4TB_SSD_1/DJI_素材库
```

规则文档中的 `SV_CACHE`/`SV_BACKUP/DJI_素材库` — **与当前 config 不一致，需要用户确认权威路径**。

### 1.9 Met / 艺术史频道

| 字段 | 路径 |
|------|------|
| 入口 | `agents/met_art_channel/cli.py` |
| 模块 | `pipeline.py`, `longform.py`, `render.py`, `script.py`, `sources.py`, `tts.py` |
| 配置 | `config/met_art_channel.json` |
| 批次列表 | `artworks.txt` |
| 调度 | **未找到** LaunchAgent |

### 1.10 Holiday albums

| 字段 | 路径 |
|------|------|
| 入口 | `python -m agents.holiday_albums.cli` |
| 配置 | `config/stateverge_holiday_albums_v1.json` |
| 数据 | `data/holiday_albums/`（`_suno_queue.csv`, `_suno_md5_ledger.json`） |
| 季节 runner | `scripts/seasonal/run_holiday_pipeline.sh` 等 |
| 调度 | **未找到** holiday LaunchAgent |

### 1.11 Color grade

| 字段 | 路径 |
|------|------|
| 入口 | `python -m stateverge.color_grade` / `python -m stateverge.color_grade_agent` |
| 实现 | `agents/color_grade*.py`；`src/stateverge/color_grade/` |
| 配置 | `config/color_grade.json`, `config/color_grade_agent.json`, `config/color_grade_presets.json`, `config/luts/Apple_Log_to_Rec709.cube` |
| 调度 | **未找到** LaunchAgent |

### 1.12 YouTube 上传 / 调度 / 包装

| 名称 | 入口 | 数据 |
|------|------|------|
| Uploader / Packager / Scheduler | `agents/youtube_uploader.py`, `youtube_packager.py`, `youtube_scheduler.py` | `data/review_queue/`；`data/youtube/upload_history.csv`；`data/youtube/token*.json` |
| Direct upload | `scripts/nyc_auto/youtube_upload*.py` | staging dirs `data/youtube_*_direct_upload_staging/` |
| Always-publish | `scripts/always_publish/` | `config/always_publish_schedule.json` |
| 频道注册表 | `agents/registry.py` | `data/youtube/channels_registry.json` |
| Publish LaunchAgents | 音乐/PD 经 Control Center；部分 NYC/YouTube 为 `.disabled` |

### 1.13 Autonomous OS + 其他已装调度

| Label | 入口 | 间隔 |
|-------|------|------|
| `com.stateverge.autonomous` | `start_stateverge_autonomous.sh once` | 900s |
| `com.stateverge.agent.monitor` | `scripts/agent_ops_monitor.py` | 1800s |
| `com.stateverge.davinci.inventory.night` | davinci idle scheduler | 02:30 |
| `com.stateverge.envato.music.importer` | `scripts/envato_music_importer.py` | 1800s |
| `com.stateverge.tracking.autorefresh` | `scripts/tracking/run_auto_tracking.sh` | 23:30 |
| `com.stateverge.vol.dashboard` | `scripts/launch_volume_automation_dashboard.sh` | RunAtLoad |
| `com.stateverge.watch-inbox-airdrop` | `scripts/watch_inbox_airdrop.py` | RunAtLoad |
| `com.stateverge.mobile.command.agent` | **仓外** Control Center remote_agent | — |

仓库 LaunchAgent 模板：`scripts/launchd/*.plist`  
系统 crontab：本审计 **未找到**（调度以 LaunchAgents 为主）— 若有系统 crontab，**需要用户确认路径**。

---

## 2. 数据存储

### 2.1 SQLite（已打开验证 schema）

#### `suno_pipeline/data/suno.db` — `songs`

`id, suno_id, title, prompt, tags, channel, language, status, audio_url, image_url, file_path, cover_path, duration_sec, error, md5, created_at, updated_at`

#### `stateverge-music-library/data/music_library.db`

| 表 | 关键列 |
|----|--------|
| `songs` | id, title, composer, year, public_domain, category, style, bpm_range, mood, copyright_notes, series, … |
| `prompts` | song_id, version_key, prompt_text, bpm, has_vocals, status, suno_url, audio_path, … |
| `scenes` | scene_key, label, description, footage_path, … |
| `song_scenes` | song_id, scene_id, priority |
| `videos` | song_id, prompt_id, scene_id, version_type, duration_min, output_path, status, … |
| `youtube_metadata` | video_id, title, description, tags, playlist, yt_video_id, published_at, view_count, status, … |
| `pipeline_log` | run_time, stage, song_id, status, message, details |

#### `vanishing_trades/vanishing_trades.db`

- `episodes`: id, trade, lang, status, title, output_path, youtube_id, created_at, updated_at  
- `steps`: id, episode_id, name, status, artifact, error, updated_at  

#### `data/autonomous/stateverge_autonomous.db`

`assets`, `agent_runs`, `system_events`, `analytics_snapshots`, `experiments`, `hypotheses`, `youtube_uploads`, `youtube_videos`, `learning_runs`

#### `data/geo/db/geo_index.sqlite`

`assets`, `gps_points`, `visual_detections`, `route_segments`, `asset_tags`, `geo_evidence`, `scan_runs`, `map_regions`

#### `data/editor_v2/db/editor_v2.sqlite`

`scene_dna`, `editor_decisions`, `editor_feedback`, `editor_versions`, `scene_performance`, `editor_runs`, `schema_migrations`

#### `scripts/auto_caption/knowledge.db`

`locations`（name, lat/lng, knowledge_zh/en, …）, `usage_log`

#### 其他

| DB | 路径 |
|----|------|
| Video-agent registry | `video-agent/db/production_registry.db`, `video-agent/db/media_index.db` |

### 2.2 CSV 队列 / Ledger

| 路径 | 用途 |
|------|------|
| `data/suno_queues/gothic_worship_unraveling.csv` | Suno 批量队列 |
| `data/holiday_albums/_suno_queue.csv` | Holiday Suno 队列 |
| `data/youtube/upload_history.csv` | 上传历史 |
| `vanishing_trades/data/asset_library/asset_library.csv` | VT 素材库 |
| `data/emotion_assets/emotion_publish_plan.csv` | Emotion 发布计划 |
| `stateverge-classic/content_calendar.csv`, `classic_library.csv` | Classic 频道 |

### 2.3 JSONL Memory（可直接反馈给 Super Agent）

#### Music Label Agent — `data/music_label_agent/memory/`

| 文件 | 行数（审计时） | 用途 |
|------|----------------|------|
| `songs.jsonl` | 30 | 曲目记忆 |
| `strategies.jsonl` | 5 | 策略 |
| `experiments.jsonl` | 1 | 实验 |
| `failures.jsonl` | 6 | 失败 |
| `failure_dna.jsonl` | 3 | 失败 DNA |
| `generation_learning.jsonl` | 2 | 生成学习 |
| `winners.jsonl` | 1 | 赢家 |
| `top_candidates.jsonl` | 3 | 候选 |
| `youtube_experiments.jsonl` | 3 | YT 实验 |
| `youtube_snapshots.jsonl` | 3 | YT 快照 |
| `budget_state.json` | — | 预算状态 |

**代码引用但磁盘上未找到:** `confirmed_winners.jsonl`, `possible_winners.jsonl` — **未找到（按需创建）**

#### Autonomous strategy — `data/strategy/`

`current_strategy.json`, `experiments.jsonl`, `hypotheses.jsonl`, `learning_observations.jsonl`, `strategy_history.jsonl`

#### Shorts / Holiday ledgers

`data/music_shorts/shorts_ledger.json`, `raw_shorts_ledger.json`, `data/nyc_shorts/hook_shorts_ledger.json`, `data/holiday_albums/_suno_md5_ledger.json`, `data/ai_usage/ai_usage_ledger.json`

---

## 3. 分析 / 学习能力

| 能力 | 路径 | 说明 |
|------|------|------|
| YouTube analytics（Autonomous） | `src/stateverge/autonomous/youtube_analytics.py` | 写入 `analytics_snapshots` / `youtube_videos` |
| Learning cycle | `src/stateverge/autonomous/learning_cycle.py`, `src/stateverge/learning/*` | 闭环学习 |
| AML YouTube 实验 | `agents/music_label_agent/youtube_experiment.py` + CLI | JSONL memory |
| Music EN SEO | `data/youtube_music_en_analytics/`；`scripts/music_en/apply_en_title_seo.py`, `weekly_quality_review.py` | 存在 |
| Music ZH SEO | `data/youtube_music_zh_analytics/`；`scripts/music_zh/monthly_seo_review.py` | 存在 |
| NYC analytics snapshot | `data/youtube_nyc_analytics/channel_videos_snapshot.json` | 存在 |
| Trend research | `/Volumes/SV_BACKUP/trend_drive/research/latest_research.json` | **在外置卷，不在 repo `data/`** |
| Editor V2 research docs | `data/editor_v2/research/` | 文献卡片，非 YT 指标 |
| Dashboards | `data/autonomous/dashboard.{html,json}`；`data/music_label_agent/dashboard.json`；Studio `src/studio_dashboard/app.py`（**FastAPI :8765**） | — |
| 卷 dashboard | LaunchAgent → `/Volumes/StateVerge/07_AUTOMATION/scripts/dashboard.py` | **未找到**（卷未挂载或路径已变） |

---

## 4. Super Agent 可直接调用的模块（不重写）

### 4.1 高优先 CLI（AI MUSIC species adapter 首选）

```bash
.venv/bin/python3 scripts/trend_drive/run_pipeline.py {plan|research|research-apply|gen-prompts|suno-generate|…}
.venv/bin/python3 scripts/music_label_agent.py {once|status|validate-v21|import-youtube|youtube-feedback}
.venv/bin/python3 agents/music_channel.py …
.venv/bin/python3 agents/music_v2_zh.py …
.venv/bin/python3 agents/music_v3_zh.py …
```

### 4.2 其他可调用系统

```bash
.venv/bin/python3 -m agents.holiday_albums.cli …
.venv/bin/python3 -m agents.met_art_channel.cli …
cd vanishing_trades && python3 main.py …
.venv/bin/python3 -m stateverge.autonomous {once|loop|status|health|dashboard|…}
.venv/bin/python3 -m stateverge.geo …
.venv/bin/python3 -m stateverge.editor …
.venv/bin/python3 -m stateverge.color_grade …
bash start_stateverge_autonomous.sh once
```

### 4.3 可反馈进 Super Agent memory 的数据面

| 数据源 | 建议用途 |
|--------|----------|
| `data/music_label_agent/memory/*.jsonl` | AI MUSIC opportunity / experiment / winner / failure |
| `/Volumes/SV_BACKUP/trend_drive/research/latest_research.json` | capability / market signal |
| `data/strategy/*.jsonl` | autonomous experiment 对照 |
| `data/autonomous/stateverge_autonomous.db` → analytics_snapshots | 真实表现反馈 |
| `data/youtube/upload_history.csv` + channels_registry | 分发/发布状态 |
| `stateverge-music-library/data/music_library.db` | 曲库规模与状态 |
| `suno_pipeline/data/suno.db` | 生成成本/成功率信号 |

### 4.4 UI / 批量表面（澄清）

| 表面 | 路径 | 栈 |
|------|------|-----|
| Studio Dashboard | `src/studio_dashboard/app.py` | **FastAPI**（非 Flask） |
| 卷 automation dashboard | `/Volumes/StateVerge/07_AUTOMATION/scripts/dashboard.py` | **未找到** |
| VT batch_watch | LaunchAgent | 通知轮询，非 Web UI |
| Holiday Suno UI 安装脚本 | `scripts/seasonal/install_holiday_suno_ui.sh` | 安装器存在 |
| **Flask 批量 UI** | | **未找到，需要用户确认路径**（全仓 `import flask` / `Flask(` 无匹配） |

---

## 5. 仓外依赖（Sibling / 卷）

| 位置 | 角色 |
|------|------|
| `/Users/ziweizhang/StateVerge_Control_Center/runners/` | 音乐 EN/ZH/PD 日更发布、idle prerender、Suno expand |
| `/Volumes/SV_BACKUP/trend_drive/` | Trend Drive 研究与生产数据根 |
| `/Volumes/Stateverge/MASTER_IMPORT/.../DJI_素材库` | NYC long 当前 config 素材源 |
| `/Volumes/StateVerge/07_AUTOMATION/` | 卷 dashboard（审计时脚本缺失） |

---

## 6. 缺口裁定（V1 不阻塞）

用户 2026-08-20 确认：下列缺口 **不阻塞 V1**，且第 1 步不得 install/enable/repair LaunchAgents、不得改素材路径、不得为匹配旧描述新增 Flask。

| 常量 | 值 | 说明 |
|------|-----|------|
| `FLASK_UI` | `NOT_FOUND` | 仓内无 Flask；不以旧描述补建 |
| `FASTAPI_STUDIO` | `CONFIRMED` | `src/studio_dashboard/app.py` |
| `DOCUMENTATION_DRIFT` | `TRUE` | Vanishing Trades：代码 = step1–step8 + quality_gate + review + deliver；不以旧「11 步」强行改写 |
| `PATH_RESOLUTION_STATUS` | `AMBIGUOUS` | NYC DJI：`CONFIG_PATH=MASTER_IMPORT/...`；`DOC_PATHS=SV_CACHE/SV_BACKUP`；第 1 步不改路径；未来用 `storage_registry` 统一解析 |
| LaunchAgents 非活跃 | 仅记录状态 | V1 Super Agent **不依赖**旧 LaunchAgents 启动；禁止 auto install/enable/restart/repair |

### 仍记录但不阻塞

| # | 项 | 状态 |
|---|----|------|
| 1 | 活跃 `com.stateverge.nyc_long_daily` | 仅 `.disabled`；仓库有模板 |
| 2 | Trend Drive / Holiday / Met / Color grade / Music V2–V3 LaunchAgents | **未找到 / 未活跃** |
| 3 | `data/**/latest_research.json`（repo 内） | **未找到** — 在 SV_BACKUP 卷上 |
| 4 | 系统 crontab | **未找到** |
| 5 | 卷 dashboard 脚本 | **未找到** |
| 6 | AML `confirmed_winners.jsonl` / `possible_winners.jsonl` | **未找到**（按需创建） |
| 7 | `com.stateverge.ssdcheck` / `airdropimport` | 安装器存在，plist 当前未装 |

---

## 7. 对 Super Agent V1 的直接含义

### AI MUSIC species（adapter，不重写）

可直接对接：

1. `scripts/music_label_agent.py` + `data/music_label_agent/memory/`（实验/赢家/失败闭环最完整）
2. `scripts/trend_drive/run_pipeline.py` + `/Volumes/SV_BACKUP/trend_drive/research/`
3. `suno_pipeline/data/suno.db` + `scripts/suno/`（生成执行层）
4. `agents/music_channel.py` / Control Center publish runners（分发层，只读/触发，不改逻辑）

### AI SHORT DRAMA species（新建）

仓库内 **没有** 现成短剧/漫剧自动化管线可复用；可借鉴但非直接调用：

- Vanishing Trades 多步 episode 编排模式（`vanishing_trades/`）
- Met art 脚本+TTS+render 模式（`agents/met_art_channel/`）
- Parallax / Anime ComfyUI 管线（视觉生成，非短剧叙事）

短剧 V1 应作为 **全新 research agent**，不得改写上述系统。

### 调度现实

大量生产调度在 **LaunchAgents + Control Center runners**，不在单一 cron。Super Agent 应作为 **决策/发现层**，通过 CLI 调用现有入口，而不是接管 LaunchAgents。

---

## 8. 审计结论（第 0 步完成）

| 检查项 | 结果 |
|--------|------|
| 音乐 / Suno / Label Agent 管线可定位 | PASS |
| Vanishing Trades 可定位（8-step 代码） | PASS（步数口径 WARNING） |
| GPS 字幕 / Geo 可定位 | PASS |
| 图像生成管线可定位 | PASS（无专用调度） |
| SQLite / JSONL / CSV 存储可定位且 schema 已读 | PASS |
| YouTube analytics / learning 可定位 | PASS |
| Flask 批量 UI | FAIL → 未找到，需用户确认 |
| 外置卷 research 可读 | PASS（SV_BACKUP 已挂载） |
| 可调用 CLI 清单可用 | PASS |

**下一步（等你确认后再做）:** 第 1 交付 — 目录骨架 + `configs/` + 空主循环（跑通但不做实际研究）。
`)
