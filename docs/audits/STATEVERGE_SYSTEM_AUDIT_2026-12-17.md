# StateVerge 第一阶段技术审计报告

2026-12-17 · 只读审计 · 脱敏存档

项目已具备本地内容生产与自动发布基础。建议保留生产系统，增量完善版本恢复、统一调度、模型执行和生产安全控制。第一阶段没有写入、删除、移动文件，没有启动或停止服务、安装软件、调用付费模型、登录账号、发布或交易。本存档在第二阶段授权后生成。路径以项目根目录为基准，省略本机用户目录。

## 一、项目结构与审阅范围

主项目 StateVerge 包含 agents（music_video_renderer、youtube_packager、youtube_scheduler、youtube_uploader、quality_check）、stateverge_super_agent（core、configs、memory、intelligence、experiments、evidence）、academy、src（stateverge、mix_engine、presenter_pipeline）、scripts（music_shorts、nyc_auto、media_intel）、config、tests、docs、data、artifacts、reports、logs。
独立目录 StateVerge_Control_Center 包含 backend、frontend、frontend_v2、remote_agent、runners、launchagents、scripts。外部卷 Stateverge 存放素材、音乐及部分生产代码，SV_CACHE 用于缓存，SV_TRANSFER 用于传输。用户 Library/LaunchAgents 负责 macOS 调度。目录存在不等于功能完成。

重点阅读或抽查 Control Center、Super Agent、Mix Engine README，STATEVERGE_ACADEMY_IMPLEMENTATION_PLAN.md、EDITOR_V2_TEST_REPORT.md、README_PRESENTER_PIPELINE.md，音乐、YouTube 策略、素材处理文档，两套前端与第三方 DaVinci Resolve MCP 的 AGENTS.md，环境变量和脚本样例及主要 JSON。两项目根未发现统一 AGENTS.md。前端有 Next.js 开发约束。未逐篇审阅所有子项目、依赖与历史文档。

## 二、Git 状态

主仓库 feature/editor-v2，提交 d3c8b06。跟踪 676 文件，93 项已修改未暂存，582 个未跟踪条目，暂存 0。未跟踪目录可能含多个文件，包括 academy、agents、stateverge_super_agent、YouTube 上传、调度和打包测试及多项新配置。权限、自动发布、存储映射配置存在未提交修改。Control Center 不属于 Git 仓库。风险严重，现有 Git 历史不足以恢复生产系统。未执行 Git 写操作。

## 三、完成程度

核心视频、Shorts、FFmpeg 代码已确认。Control Center、Super Agent、路由、YouTube、调度、数据库、Academy 有实际实现或部署证据，仍需验收。统一审批、端到端自动学习未证实完成。实现证据不等于重新通过端到端测试。

## 四、模块与证据

### Control Center

backend/main.py、backend/db.py、start_server_mode.sh。已核对 /api/status、/api/dashboard、/api/inbox、/api/media-index、/api/media-index/rebuild、/api/pipeline-status、/api/stateverge-doctor、/api/publish-pack、/api/jobs/shorts-cut-upload、/api/jobs/nyc-cut-upload、/api/automation/status、/api/jobs。涵盖状态、诊断、收件箱、素材索引重建、发布包、剪辑上传、任务记录。Shorts 有并发保护与过期锁检查。脚本使用 frontend，默认回环地址后端 8765、前端 3000。frontend_v2 迁移关系未明，启动会写健康快照，CORS 允许所有来源，敏感操作鉴权待核。端口未观察到监听，不能判定停服。缺少 Git 保护。

### Super Agent

core/super_agent.py 第 193 行启动、第 319 行调用路由、第 364 行写报告。结合 core/brain_router.py、existing_adapters.py、registries.py 和 README，确认配置加载、数据源、注册情况、健康检查、路由决策与报告。尚未证明能自主发现机会、创建可执行 Agent、完成实验验收淘汰、可靠跨 Agent 队列、统一重试、生产审批回滚和持续自主学习。保留现有框架。

### 模型路由

configs/model_router.json、budget.json 定义 13 条任务路由，Cursor 用于深度推理和代码审查，Claude 已登记，OpenAI 用于提取分类，Local 用于批量分类、去重、校验。brain_router.py 包含 detect_providers、route、record_model_call、health_summary、首选与备用提供方、本地降级和拒绝决策。当前阶段只做检测决策。真实调用、权限额度、可用模型、实际费用账、统一接入及预算阻断未验证。

### 视频、Shorts 及 FFmpeg

agents/music_video_renderer.py 实现中间视频、拼接列表、合成、H.264、音乐交叉淡化、最终渲染、子进程超时与失败处理。另有 Mix Engine、Presenter Pipeline、Editor V2。Editor V2 历史报告记录 Scene DNA、EDL、素材保护和预览通过，训练与留存学习仍是接口阶段。
scripts/music_shorts/make_short.py、climax.py、schedule_shorts.py 实现音频解码与高潮分析、16:9 转 9:16、1080×1920、中心裁切与背景处理、每日时隙、生产台账、上传状态和已发布去重。--plan-only 只规划，--dry-run 仍编码并模拟上传，--no-upload 编码不上传。均未执行。
/opt/homebrew/bin 下存在 ffmpeg、ffprobe。源码调用 subprocess.run、libx264、concat、CRF、PCM 解码、尺寸转换、交叉淡化及超时返回码检查。编码器完整性、硬件加速、成片质量及长时间稳定性未实测。

### YouTube

agents/youtube_packager.py、youtube_scheduler.py、youtube_uploader.py 及 scripts/nyc_auto/publish_one_music_zh_mv_daily.py 有真实执行代码。上传器第 369、374、377 行设置隐私、创建请求和分块上传，Shorts 调度第 275–277 行上传并设置发布时间，中文日发第 104–106 行改为公开。部分底层 dry_run 默认 False，控制中心 Shorts 默认 upload=False。私密定时上传以后可能自动公开。三组测试 22 个测试方法，第一阶段未运行。

## 五、LaunchAgents

26 份 plist，23 个确认注册，4 个正在运行，3 个未确认，至少一项最近异常。batch_watch、electionx、hatch-agent、mobile.command.agent 正在运行。music_mv.autopublish、music_shorts.scheduler、music_zh_mv.publish_one_daily、pd_classic_mv.autopublish、music_mv.idle_prerender、music_zh_mv.idle_prerender、video_training_agent、edit_learning_agent、driving_value_train、tracking.autorefresh 最近退出码 0。退出 0 不证明上传或训练成功，定时器空闲也不表示故障。
music_zh_mv.autopublish 最近退出 1。runners/music_zh_mv_daily_publish.sh 检查库存、尝试上传、失败后渲染上传。12 月 14、15、16 日均有错误和备用分支记录，外部脚本存在。首次上传命令非零一概当空库存，网络、权限、配额错误可能引起无效渲染或重复尝试。第一阶段未确定根因。
vanishing-trades.library-fill、vol.dashboard、watch-inbox-airdrop 未确认注册。是否计划停用待核。未启用任何历史 disabled 配置。

## 六、数据库与存储

stateverge_control_center.sqlite3 文件 167936 字节，academy.sqlite 文件 94208 字节，media_embeddings.sqlite 有源码引用，GeoDB 有调用。Academy 建表源码定义 users、profiles、placement_attempts、plan_items、attempts、mistakes、daily_logs、practice_events、vocab_status、tutor_logs、sources。未读取用户记录、写库、迁移或修复。
配置含素材、原始、工作、输出根目录及缓存、备份、传输盘标识。观察到三个相关挂载卷。部分代码直接依赖 /Volumes/Stateverge/VIDEO_LIBRARY/，完整恢复还需外部代码、数据库、索引、配置和调度记录。

## 七、Academy

academy/app.py、db.py、planner.py、tutor.py、tests/test_academy.py 支撑注册登录、资料、中英切换、ESL 与数学测评、学习计划、练习、错题、词汇进度、统计、SQLite 和健康接口。2026-11-17 实施文档记录 8 项测试通过，耗时 0.302 秒，当前源码确有 8 个方法。使用临时目录和 TestClient，第一阶段未运行。tutor.py 返回 paid_provider_not_built，付费模型教练未完成。队列、重试、人工审批列为后续内容。

## 八、安全检查结果

隔离 Python 内存 AST 检查未导入业务模块，未生成字节码。Academy 13、agents 98、Super Agent 22、tests 17、src 223、scripts 572、Control Center backend 4，共 949 个 Python 文件解析通过。识别 141 个 test_ 函数或方法，不等于测试通过数。主配置 75 个 JSON、Super Agent 9 个 JSON、26 个 plist 解析通过。Control Center 启动脚本语法通过，Git、FFmpeg 路径、主要 SQLite 存在性、launchd 注册检查已完成。
未执行 pytest、unittest、前端构建、服务启动、HTTP 探测、编码、数据库迁移写入、YouTube 请求、模型连接、生产重跑。语法通过不证明依赖、业务或生产流程正确。

## 九、启动与测试入口（只记录，第一阶段未执行）

- 控制中心 ./start_server_mode.sh
- 后端 uvicorn main:app --host 127.0.0.1 --port 8765
- 前端 npm run dev -- --hostname 127.0.0.1 --port 3000
- Super Agent .venv/bin/python3 -m stateverge_super_agent.core.super_agent
- Academy .venv/bin/python3 -m academy
- Academy .venv/bin/python3 -m unittest academy.tests.test_academy -v
- YouTube python -m unittest discover -s tests -p 'test_youtube*.py'
- Shorts python3 scripts/music_shorts/schedule_shorts.py --plan-only

启动可能分别写健康报告、初始化数据库、写检查记录。

## 十、复用建议

P0 保留渲染、上传、Shorts 计划台账去重、Control Center 后端，补审批保护。P1 复用路由、Super Agent、Academy、SQLite、LaunchAgents，完善预算、任务验收、备份迁移和监控。P2 补 Editor V2 真实素材与学习验证。没有全面重写的证据。

## 十一、风险

严重风险包括未版本化生产代码与控制中心、自动公开能力、中文 MV 异常。高风险包括入口默认行为不一致、外部卷依赖、中文双入口防重复未核、控制接口权限未完整验证、模型预算未统一验证。中风险包括双前端、端到端验收不足、恢复未验证。原任务均保留，仍可能自行执行。

## 十二、实施顺序

第二阶段建立代码清单、分类、备份、Git 基线、控制中心版本管理方案、发布入口映射和中文 MV 诊断。第三阶段修复中文发布、分类失败、统一审批模拟执行、跨任务去重、存储检查和恢复告警。第四阶段确定主前端、统一任务视图、调度结果、库存发布、审计审批。第五阶段统一模型接口、本地优先预算、队列重试、授权和验收，预算批准后再接真实模型。第六阶段完善 Academy 测试、数据保护、受控路由、教练及统一运维。

## 十三、第一阶段结束时的待批清单

A1 本地备份，A2 忽略规则，A3 Git 基线，A4 控制中心初始化，A5 隔离测试，A6 测试服务，A7 测试编码，A8 中文 MV 诊断修复，A9 调度调整，A10 数据库迁移，A11 依赖安装升级，A12 真实模型，A13 真实上传，A14 自动发布变更。以上为当时的待批事项。公开发布、付款、真实交易、删除、账号变更和生产修改须独立明确授权。建议先保护版本及隔离验证，暂不扩大生产自动化权限。
