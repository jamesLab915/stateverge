# StateVerge 开发交接

新会话先读 docs/PROJECT_STATUS.md、AUTHORIZATION_POLICY.md、MASTER_PLAN.md 和 DECISION_LOG.md，再按 SYSTEM_ARCHITECTURE.md 定位两个修复工作树。先确认分支、HEAD 和已有改动。不要在定时任务指向的目录开发。Control Center 是独立仓库。
只使用隔离队列、临时数据库与测试素材。遵循 docs/OPERATIONS_RUNBOOK.md 和 RECOVERY_PLAN.md。报告中区分真实调用、模拟、未验证，禁止回显凭据或个人数据。提交前对显式路径检查差异、秘密、体积和测试。完成时更新项目状态及决策，不把对话当成持久化授权。
