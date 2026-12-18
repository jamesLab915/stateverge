# 隔离运营架构

沿用 [自主系统架构](autonomous/ARCHITECTURE.md)。主项目 stateverge_super_agent/core/bridge.py 提供 MCP stdio。operations.py 复用 scripts/job_orchestrator 的记录生成逻辑，用独立 SQLite WAL 保存任务、依赖、设备、事件、模型请求和证据快照。禁止将 WAL 队列放在 NAS 或共享盘。
local_executor.py 的 Planner 只识别 MASTER_PLAN 中的白名单。Executor 固定读取状态、Git 汇总与证据，Reviewer 校验结果，Quality Gate 等待所有必要子项完成，Security Gate 拒绝越权和模型请求，Recovery 在下一轮领取时回收失效租约。失败或警告产生后续建议，审批前不会执行。验收通过只表示读取和检查完成，库存不足仍阻止生产。
设备心跳周期 25 秒，90 秒失联。事务领取、并发槽与租约防止旧执行者写回。断点只记录检查阶段，重试会重新读取幂等证据。Pro 为本地执行者，Air 仅模拟，NAS 用于归档，SV_CACHE 作缓存，SV_TRANSFER 作交换，SV_BACKUP 作独立恢复。暂不允许跨设备写同一库。
Control Center 的 remote_agent/safe_bridge.py 适配签名移动命令，未接入线上执行器。backend/ops_status.py 用只读连接提供 /api/operations，前端 /operations 每 10 秒更新。backend/ops_mcp.py 是未挂载的单操作员 HTTP 适配器，要求独立校验器和回环来源。它只负责接收和查询，需要同库的本机 worker。禁止在生产主应用直接挂载。
MediaIndex 保存合成内容指纹，evidence.refresh 从隔离索引及已选快照提取汇总，时间戳代表采样时刻。仓库之外的素材、配置、账本及外部 Python 入口不随 Git 切换。
