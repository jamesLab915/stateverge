# 本机通信与验收

同时参考 [旧运行手册](autonomous/OPERATIONS.md)。从隔离主工作树运行以下独立验收。它创建私有临时配置和测试队列，Codex 调用 MCP 后由第二个 App Server 仅读取项目状态。验收要求 COMPLETED、fs/readFile、摘要匹配。不会配置个人客户端。

```sh
python3 -IBS scripts/ops/check_codex.py
```

## 一次性接入选项

本机已实测 ChatGPT.app 携带的 Codex 0.179.0-alpha.5.1。若选用本机 Codex 作为入口，经确认后从隔离主目录执行以下注册命令，或在 Codex 的 MCP 设置填入同样的命令和参数。保持应用为普通用户。先用只读配置，检验 tools/list 为 8 项。需要 11 项时在同一配置的 serve 前加入 --allow-tasks --worker。该步骤持久修改客户端配置，本轮未执行。

```sh
STATE="$HOME/Library/Application Support/StateVerge/Bridge"
codex mcp add stateverge -- "$PWD/scripts/ops/bridge" --state "$STATE" serve
```

状态目录由启动器创建，必须为本机独占的绝对真实路径，权限 0700。不同目录不共享任务。正式启用前在隔离环境中调用 evidence.refresh(queue, inventory, backup) 导入经核验的库存和快照证据。无证据时禁止将缺失值当作健康。控制中心测试后端使用独立环境，PYTHONPATH 按 backend、控制中心根、主项目根、主项目 src 排列，SV_OPS_STATE 指向同一目录。前端与后端仅限 127.0.0.1，默认前端来源 http://127.0.0.1:3000。

首项任务必须为 submit_task，参数 {"kind":"project_status","request_id":"first-read-01"}。用返回的 id 作为 job_id 调 get_task_status、get_task_result 和 get_execution_logs。断开后重新查询，同一 request_id 只创建一次。之后可选 review、inventory、check_backup、diagnose、supply_plan、repair_plan。review_changes 返回主项目变更统计，不传文件正文。list_tasks 返回最近 100 项。get_system_status、get_project_status 和 get_device_status 读取状态。cancel_task 和 request_approval 仅限 MCP 自建任务。审批请求不等于批准。
操作员在本机终端运行 scripts/ops/bridge --state "$STATE" 加 stop 或 resume。approve、deny、rollback 后接任务 ID，rollback 仅记录只读任务无需撤销。关闭 stdio 会结束随进程运行的 worker。禁止使用生产调度常驻。

## ChatGPT 网页端

[官方资格说明](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) 列出 Business、Enterprise/Edu 网页版。不能据此认定 Plus 已有完整读写权。由本人确认当前工作区是否出现添加自定义 MCP 的入口以及写工具权限。不要交付密码或会话信息。
若具备资格，先批准单操作员 OAuth 配置和传输方案。接入受信任的授权服务器，校验签名、签发者、资源受众、有效期和主体，提供受保护资源发现信息。使用短期 sv.read，按需增加 sv.tasks。禁用记录请求头的日志。独立运行已验证的适配器和 worker。通过[官方连接流程](https://developers.openai.com/apps-sdk/deploy/connect-chatgpt/)选择 HTTPS 或[安全隧道](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)。优先出站隧道，需平台项目和工作区关联、隧道读取与使用权限、客户端安装及专用运行密钥。隧道不能替代用户认证。未完成验证前禁止暴露端点。
在网页添加自定义 MCP，选择私有草稿、配置授权和资源地址、授权只读工具，再单独启用任务写入。新对话选中连接，执行上述首项任务并查询结果。记录脱敏 ID、摘要、拒绝越权结果和重连结果，验收后再考虑开放范围。撤销时先急停，再停专属测试连接，撤销授权和专用凭证，保留审计记录。
若无资格，优先用本机 Codex 一个入口完成任务与报告查询。另一选择是自建 OpenAI API 客户端，需要独立计费和预算，不会接管现有 ChatGPT 对话。禁止自动订阅、计费或切换工作区。

## 第五阶段沙箱
scripts/ops/sandbox_service.py 使用 -IBS 运行，参数为专用 phase5 绝对目录。仅在授权完成、既有隧道空闲且核对专用 profile 后运行。仅回环 18784、18785，窗口 45 分钟，隧道最多启动五次。密钥仅传给隧道子进程。每 15 分钟刷新签名公钥，OAuth 用户续期仍由客户端处理。
固定任务 project_status 调用 Codex 本地文件读取，自动复核散列、字段、传输和零成本。review 只查看 Git 概要。自主模式按状态文件摘要去重。禁止接受任意文本指令、外部路径或模型调用。仅注册 local-pro，Air 和 NAS 待验证后分别承担调度和归档。
紧急停止使用 emergency_stop 或在 phase5 目录创建 STOP。保持停止标记和隔离库，确认子进程退出。回滚时恢复原只读进程的既有操作流程，切勿共用任务目录。授权失效时停止验收并重新登录，不自动放宽范围。
隧道重连使用带上限、抖动和次数预算的指数退避，并遵守 Retry-After。只读 profile 与沙箱 profile 共用同一条主隧道，禁止同时启动两个 tunnel-client。生产只读入口使用 18764/18765。GED 教材读写与视频采集仅在受控沙箱网关和 Codex `stateverge_ged` 接口开放，目录限定 academy/ged-materials，并追加 audit.jsonl。只读 profile 保持只读。
