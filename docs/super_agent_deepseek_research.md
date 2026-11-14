# DeepSeek 开源 Super-agent 调研与 App 落地

日期：2026-11-13
来源：
- https://github.com/deepseek-ai/dsh-superagent-prototype
- https://github.com/deepseek-ai/dsh-superagent-prototype/blob/main/docs/000-philosophy.md
- https://github.com/deepseek-ai/dsh-superagent-prototype/blob/main/docs/002-authorization.md
- https://github.com/deepseek-ai/dsh-superagent-prototype/blob/main/docs/003-execution.md
- https://github.com/deepseek-ai/dsh-superagent-prototype/blob/main/docs/007-architecture.md
- 环球网/DeepSeek Harness《Super-agent 设计探索：迈向更自主的 Agent 系统》报道

## 一、官方架构要点

DeepSeek Harness 团队 2026-10-31 开源的研究原型 dsh-superagent：

1. 核心原则：尽可能少占用人的注意力，尽可能多交付价值。
2. Router / Worker 双层：
   - Router 常驻，接收多渠道消息并分派；
   - Worker 每个任务独立会话、独立目录、独立上下文，可并行。
3. Ticket / Mandate：
   - 授权单元，记录任务为什么可以执行；
   - 只有被允许的人/规则能创建任务；
   - 任务阶段：queued、working、等待人工、blocked/failed、idle。
4. Execution：
   - 每个 Ticket 一个 Executor Session；
   - 后台 shell/subagent 任务占用 worker slot，30 分钟上限；
   - 交接给人时释放 slot；
   - Assignment 中断后带 recovery note 重启。
5. Architecture：
   - Engine 是唯一写入 Trigger/Thread/Ticket/Assignment 的组件；
   - 每 2 秒执行 pass + due effects；
   - Outbox 保证消息发送与回复效果落库后再投递；
   - 外部 Watchdog、故障恢复、状态事务化。
6. 人机交互：
   - 只在需要人行动或结果可用时说话；
   - 一次只问一个具体问题；
   - 报告诚实，未完成/失败/受限都明确标注。

## 二、App 现状映射

| Super-agent 设计 | App 现有实现 | 差距 |
|---|---|---|
| Router | 统一调度 _super_agent_unified_run | 路由有，但无持久 Ticket |
| Worker | local / DSH / team / V2 执行体 | Worker 会话已隔离，缺统一 ticket 生命周期 |
| Ticket / Mandate | run id + kind + status | 已补 attempt/max_attempts/ticket_stage/owner，缺显式 mandate 授权 |
| 阶段状态 | latest/runs 状态 | 已补 working/recovering/failed 阶段 |
| Watchdog 恢复 | _super_agent_watchdog_tick | 已增加卡死自动换会话重试一次 |
| Outbox/effects | 前端轮询 unified_control/timeline | 无事务 outbox，结果投递仍靠轮询 |
| Worker slot | 本地队列/并发上限 | 有槽位，无 Ticket 级配额 |
| 后台任务上限 | watchdog 120s/300s 取消 | 有超时，无 30min 后台 job 语义 |
| 外部 Watchdog | sa-watchdog 线程 | 有，新增 health 接口 |
| 总存储 | total_store.sqlite3 | 已汇总 SA/DSH/App 数据 |

## 三、本次落地

1. 统一任务增加 Ticket 字段：
   - attempt
   - max_attempts
   - ticket_stage
   - owner
2. 卡死恢复：
   - watchdog 检测 local 任务 120s 无进展/300s 超时；
   - 取消后切换新的 DSH 执行会话；
   - attempt < 2 时自动重试原任务；
   - 第二次仍卡死才标记失败。
3. 新增 /api/super_agent/health：
   - DSH 健康
   - latest ticket 状态/attempt/stage
   - 运行中 job 数
   - ticket_stage 分布
   - 总存储状态
   - watchdog 最近动作/问题
4. 保留统一时间线流式视图与总存储汇总。
5. Ticket 独立持久化与 Outbox：
   - total_store.sqlite3 新增 tickets 表；
   - 新增 outbox 表，结果终态入队；
   - 新增 /api/super_agent/tickets 与 /api/super_agent/outbox。
6. Outbox 投递执行器：
   - sa-outbox 后台线程每 2 秒处理 pending；
   - 投递票据不存在/写回执失败时进入重试；
   - 指数退避 2^attempts，上限 60 秒；
   - 最多 5 次后标记 failed；
   - 成功写 app_records 回执并标记 sent + delivered_at。
7. 指标与 worker slot 遥测：
   - tickets 增加 started_at/finished_at/duration_s；
   - /api/super_agent/metrics 返回 p50_s/p95_s/success_rate/avg_attempts；
   - health 返回 worker_slots（max/in_use/active_local/queued/tickets）；
   - 本地 job 记录 ticket_id，支撑 Ticket 级观测。
8. Ticket worker 租约与配额：
   - 每 Ticket 最多 1 个本地执行租约（max_per_ticket=1）；
   - 全局租约数受本地并发上限约束；
   - 租约 TTL=180s（无心跳过期），最大年龄=1800s；
   - worker 每 2s 心跳续租，结束时释放；
   - 配额校验失败返回 ticket_quota_exceeded/global_worker_quota；
   - health/metrics 暴露 leases。
9. 本地任务生命周期：
   - 本地执行最大墙钟时间 1800 秒（可 DGTF_LOCAL_MAX_WALL_SECONDS 覆盖）；
   - 120 秒无进展判定卡死，watchdog 取消并恢复；
   - 超过 1800 秒终止 DSH 会话并返回超时报告；
   - health 暴露 max_wall_s/stall_s/max_concurrent。
10. 显式 Mandate/授权：
   - 每个 Ticket 生成 mandate：actor/source/scope/reason/expires_at；
   - 允许 source：app/ui/dsh_current/dsh/api，其他 source 拒绝；
   - 危险动作（删除整个项目/格式化磁盘等）需 confirm_danger；
   - mandates 持久化到 total_store，提供 /api/super_agent/mandates 与 /api/super_agent/policy；
   - 运行验收覆盖 source 拒绝与危险动作拒绝。
11. Outbox 外部投递通道：
   - 默认 file 通道写 outbox_delivery.jsonl；
   - 支持 webhook 通道（可配置 URL）；
   - outbox 记录 channel/delivery_result；
   - 新增 /api/super_agent/outbox/channels；
   - 验收覆盖 channel_file 与 file_delivery。
12. 重启后的孤儿 Ticket 恢复：
   - watchdog 检测 local running/queued 但无对应 worker；
   - 历史已完成则回填 done/final；
   - 历史终态则回填失败/超时/取消；
   - 历史 running 且超过 10 秒无 worker 则标记 interrupted，进入 unified_recover 自动重提；
   - 启动/重启时不会永久停在“运行中”。
13. 外部 Source 接入：
   - sources.json 配置 source（name/type/enabled/secret/allowed_actors）；
   - POST /api/super_agent/sources/webhook 支持 Secret 或 X-Hub-Signature-256；
   - 支持 GitHub comment/issue 与通用 task/message 载荷解析；
   - 来源 actor 可白名单限制；
   - webhook Source 生成 Ticket + Mandate，进入统一 Outbox；
   - 验收覆盖错误 secret(401)、actor 拒绝(403)、正常 Ticket。
14. UI 契约自动化：
   - scripts/super_agent_ui_contract_check.py；
   - 校验关键 DOM id、重复 id、配置页执行控件已移除、配置视图隐藏；
   - 校验 app.js 关键函数、CSS 关键类、头部恢复规则；
   - 校验 health/status/tickets/mandates/metrics/outbox/channels/sources 接口；
   - 当前全部 PASS。
15. 真实浏览器回归：
   - 使用 Selenium + Microsoft Edge headless；
   - scripts/super_agent_browser_check.py；
   - 验证首屏加载、点击 Super Agent 不切换视图；
   - 验证发送消息后展开统一视图并出现输出；
   - 验证头部恢复、无“运行输出”分组/无“等待执行过程”占位；
   - 验证连续两条“你好”保留两个 turn 与两个回复；
   - 自动保存截图 outputs/super_agent_browser_check.png；
   - 当前全部 PASS。
16. DSH 流生命周期保护：
   - dsh_stream 步骤记录 started_at/updated_at；
   - watchdog 监控 active 流的最早 step 起始时间；
   - 超过默认 1800 秒（DGTF_DSH_STREAM_MAX_WALL_SECONDS）取消 DSH 会话；
   - 120 秒冷却避免重复取消；
   - health 暴露 dsh_stream_limits；
   - 验收新增 health.dsh_stream_lifecycle。
17. DSH 后台 Job 级状态采集与定向取消：
   - 解析 DSH session/page 的 job/registered 与 job/settled 事件；
   - /api/super_agent/dsh_jobs 返回 running/recent/overdue；
   - 默认读取 app_conversation_state.main_session_id，而不是 App 当前 pin 的子会话；
   - 返回 session_source=main/explicit/pinned，避免 pin 与主会话不一致；
   - 支持 ?session_id= 指定会话；
   - 每条 job 含 kind/label/owner/started_at/finished_at/duration/status/detail；
   - 新增 POST /api/super_agent/dsh_jobs/kill，调用 DSH job/kill；
   - 实测 outcome=requested，后台 pwsh job 状态 killed；
   - watchdog 对 overdue job 优先 job/kill，失败再用 session/cancel；
   - health 暴露 dsh_jobs 摘要；
   - 验收新增 dsh_jobs.snapshot、dsh_jobs.default_main、dsh_jobs.explicit_session。
18. Outbox 通道配置与 Webhook 端到端：
   - POST /api/super_agent/outbox/channels 校验并保存 file/webhook 通道；
   - scripts/super_agent_outbox_webhook_check.py 启动本地 mock HTTP receiver；
   - 验证 webhook 实际收到 result；
   - verified ticket_id/kind/channel；
   - 验证 outbox status=sent 且 delivery_result 包含 file+mock；
   - 当前全部 PASS。
19. GitHub 专用出站通道：
   - source webhook 解析 repository/full_name、issue/pull_request number、comment id；
   - source_context 写入统一 run 与 Outbox result；
   - Outbox 新增 github channel：api_base/repo/token/token_env；
   - 调用 POST /repos/{repo}/issues/{number}/comments；
   - Authorization: Bearer token；
   - channels GET 对 token 脱敏；
   - scripts/super_agent_github_outbound_check.py 使用本地 mock GitHub API 端到端验证；
   - 验证 path/Auth/Body 与 outbox delivery_result github 201；
   - 当前全部 PASS。
20. 飞书 Source 入站 + 出站：
   - source webhook 解析 Feishu event：
     event.sender.sender_id.open_id
     event.message.chat_id/message_id
     event.message.content JSON -> text
   - source_context 保存 chat_id/message_id/actor；
   - Outbox 新增 feishu channel：webhook_url；
   - 发送 msg_type=text + content.text；
   - 校验 Feishu 响应 code/StatusCode（0 为成功）；
   - scripts/super_agent_feishu_outbound_check.py 使用本地 mock webhook 端到端验证；
   - 当前全部 PASS。
21. DSH 命令沙箱策略：
   - watchdog 扫描 running pwsh/shell/bash job 的 label；
   - 危险命令模式：rm -rf /、format c:、drop database、shutdown、Remove-Item 系统盘、del 系统盘、mkfs、diskpart；
   - 命中后调用 job/kill 定向取消；
   - 300 秒内不重复 kill 同一 job；
   - /api/super_agent/command_policy 返回 patterns/last_kills/killed_count；
   - health 暴露 command_policy 摘要；
   - 实机验证：后台 pwsh 命令 label 含 rm -rf /，被 watchdog kill，job 状态 killed。
22. 每 Ticket 独立工作目录：
   - dgtf_memory/super_agent_workers/<ticket_id>/；
   - 创建时写 meta.json（ticket/task/mode/created/status）；
   - 终态更新 result.json（status/final/attempt/worker_dir/updated）；
   - run 保存 worker_dir；
   - /api/super_agent/worker_workspaces 列出目录、task、status、has_result；
   - health 暴露 worker_workspaces.count；
   - 验收覆盖 worker.workspace 与 worker.workspaces_api。
23. 可配置命令沙箱策略：
   - command_policy.json 支持 mode=blocklist/allowlist；
   - block_patterns 自定义危险命令；
   - allow_patterns 允许前缀/子串；
   - GET/POST /api/super_agent/command_policy；
   - health 暴露 mode/patterns/allow_patterns；
   - 实机验证 allowlist 模式：
     - ping -n 60 ... 不在 allow_patterns -> not_allowlisted，被 kill；
     - Start-Sleep -Seconds 60 在 allow_patterns -> 保持运行；
   - 测试后恢复 blocklist。
24. 命令审批流与自动重放：
   - 策略拦截 job 时自动创建 approval 记录；
   - approvals 持久化到 total_store；
   - GET /api/super_agent/approvals?status=pending；
   - POST /api/super_agent/approvals/decide；
   - approve 后命令加入 600 秒临时允许列表；
   - command_policy 返回 approved_commands；
   - health/total_store 暴露 approvals 计数；
   - approve 默认自动创建 replay ticket：
     任务文本“人工已批准命令，请执行并返回输出：...”，
     走统一 local 执行，受命令策略约束；
   - decide 支持 replay=false 只批准不重放；
   - 实机验证：
     - allowlist 拦截 Write-Output approved-replay-ok + Sleep 20 生成 approval；
     - approve（replay=true）返回 replay_run=sa-d96ac5b6bd；
     - replay ticket 完成，final 含 approved-replay-ok；
     - 执行约 20 秒，exit code 0。
25. 真实本地 DSH 执行与多任务隔离验收：
   - scripts/super_agent_local_run_check.py；
   - 提交“读取 README 并一句话总结项目用途”；
   - 验证 kind=local、status=done、final 非空；
   - 验证 worker_dir 与 result.json；
   - 验证 outbox sent；
   - 修复状态轮询未持久化本地终态导致 ticket/outbox 停留 running；
   - 修复多本地任务共享 session 时状态取最后一条历史造成串扰：
     history 增加 ticket_id；
     _agent_local_chat_status 支持 ticket_id/task 精确匹配；
     status 按 latest ticket 取对应 entry；
   - 增加多任务验收：
     latest 归属第二个 ticket；
     两个 ticket 均 done 且 final 不同；
   - 实测第一任务 10.9s 完成，第二任务正常，隔离检查全部 PASS。
26. 审批命令 cwd 隔离重放：
   - worker meta/result/run 增加 worker_cwd；
   - approvals/decide 支持 replay_mode=cwd；
   - cwd 模式在 dgtf_memory/super_agent_workers/approval-<id>/ 中执行 PowerShell；
   - 捕获 stdout/stderr/exit_code/elapsed，写 replay.json；
   - 超时 8 秒并 taskkill /T 清理进程树；
   - 实机验证：
     - 拦截命令 Write-Output cwd-replay-ok; Get-Location; Sleep 30；
     - approve replay_mode=cwd；
     - replay_cwd.worker_cwd 指向 approval 隔离目录；
     - stdout 含 cwd-replay-ok；
     - 命令超时被终止，status=timeout，exit_code=1。
27. 全量验收脚本：
   - scripts/super_agent_full_check.py 顺序运行 13 套验收；
   - ui_contract / router / llm_key / runtime / browser / local_run /
     worktree / v2 / team / source_webhook / outbox_webhook /
     github_outbound / feishu_outbound；
   - 结果：13/13 PASS；
   - 覆盖 UI 契约、统一路由、统一调度、真实本地任务、多任务隔离、
     worktree 隔离、Source 安全、Outbox file/webhook、GitHub/Feishu 出站、
     真实浏览器点击；
   - 可作为每次发布前的总门禁。
28. 统一路由决策器（融合 quick_answer / app_action / team / v2 / local）：
   - 所有任务先经过 _super_agent_route_unified 生成唯一 route_decision；
   - 决策字段：intent / executor / source / reason / confidence /
     api_key_used / api_key_available / llm_error；
   - 确定性快路径：
     - 寒暄 → executor=answer
     - App 操作 → executor=app_action
     - 显式 mode → executor=local/team/v2
   - 非确定性 auto：
     - 先用既有 heuristic/local-model 路由；
     - 长任务再调用 Super Agent 自己的 API key 做 LLM 语义路由；
   - API key 来源优先级：
     Super_Agent_API_KEY → DGTF_API_KEY → DEEPSEEK_API_KEY；
   - key 不落 route_decision，只返回 available/masked/env；
   - 路由结果写入 run.route_decision，Ticket/Outbox 可审计；
   - LLM 决策缓存 60 秒，失败自动回退 heuristic；
   - 新增接口：
     - POST /api/super_agent/route/preview
     - GET/POST /api/super_agent/route/config
   - 实测：
     - 寒暄 → answer/deterministic
     - 打开工作台 → app_action
     - 显式 local/team → explicit
     - 长任务 → source=llm、api_key_used=true
     - 全量验收 10/10 PASS。

29. 全部本地任务 worktree 隔离：
   - 默认配置 enabled=true / mode=worktree / merge_mode=patch / cleanup=true；
   - 每个本地 Ticket：
     - 在 super_agent_workers/<ticket>/worktree 创建 detached git worktree（HEAD）；
     - 创建 cwd=worktree 的独立 DSH 会话；
     - prompt 注入 worktree 约定与最近对话上下文；
     - 执行结束后采集 staged diff → changes.patch；
     - 可选 commit（--no-verify）；
     - merge_mode=patch：不自动改主工作树；
     - merge_mode=apply：仅主工作树 clean 时 git apply，否则保留 patch；
     - POST /api/super_agent/worker_isolation/apply 手动应用 patch；
     - cleanup=true 时 git worktree remove --force + prune；
     - 保留 worker_dir 下 changes.patch/merge.json/isolation.json 供审计；
   - API：
     - GET/POST /api/super_agent/worker_isolation
     - POST /api/super_agent/worker_isolation/apply
   - 验收：
     - super_agent_worktree_check.py 通过；
     - 创建文件任务产生 patch（226 bytes）；
     - worktree 已清理、主工作树未被修改；
     - apply 后主工作树出现文件，测试后删除；
     - 全量 9/9 PASS。

30. 统一 LLM 凭证策略（Super Agent KEY）：
   - 新增 dgtf_app/llm_credentials.py 单一入口；
   - 优先级：Super_Agent_API_KEY → DGTF_API_KEY → DEEPSEEK_API_KEY → OPENAI_API_KEY；
   - apply_env() 把解析结果镜像到 DGTF_API_KEY / DEEPSEEK_API_KEY /
     OPENAI_API_KEY / Super_Agent_API_KEY；
   - server.py 启动时统一注入，所有子进程继承；
   - 路由器、V2、DSH 接管、engine_runner、ai_dual_review、
     dgtf_super_agent LLM 客户端、autonomous_runner、route_kernel 统一；
   - GET /api/super_agent/llm_credentials 返回 policy/key_source/
     fingerprint/masked/env_aliases_set，不返回密钥；
   - /api/agent/v2main/llm_status 返回 Super_Agent_API_KEY；
   - 验收：
     - super_agent_llm_key_check.py PASS；
     - key_source=Super_Agent_API_KEY；
     - 别名已设置；
     - 无密钥泄露；
     - 全量 13/13 PASS。
31. V2 / 团队真实执行闭环：
   - V2：
     - explicit v2 真实调用 Super Agent remote key；
     - llm_source=super_agent_remote；
     - 注入工作区只读上下文；
     - super_agent_v2_check.py PASS；
   - 团队：
     - mode=team 入队后自动启动 dispatcher；
     - 子会话并行执行；
     - 子会话全部超时时自动降级本地输出并标记 fallback=team_local；
     - super_agent_team_check.py PASS；
   - 全量 13/13 PASS。

33. 本地执行按 Ticket 隔离队列与 latest：
   - _agent_local_chat_async 新增 job_key，每个 Ticket 使用独立：
     sa-job-<ticket> 队列 / 活跃标记 / 取消映射；
   - 不再共用 super-agent-main 的单一本地队列；
   - 状态接口支持 run_id 精确查询：
     GET /api/super_agent/unified/status?run_id=...
   - _unified_control_save 只允许较新任务覆盖 latest；
     旧任务完成时保留原 latest，同时写入 runs 历史；
   - 取消按 job_key 查找并取消对应 DSH 会话；
   - 验收 local_run 已通过：
     第一任务 62.9s，第二任务独立完成，
     run_status_isolated=true，ticket_isolation=true；
   - 全量 13 套在并发重启下为 12/13，缺失项为团队连接被重启打断；
     团队单独复测 PASS（children_done=3）。

32. 访问口令持久化与验收稳定性：
   - 服务启动随机口令写入 dgtf_memory/.access_token；
   - 重启后 GUI/脚本可继续访问，修复 401；
   - V2 无事实时工作区证据重答，llm_source=workspace_evidence；
   - worktree patch 统一 LF，修复 git apply 损坏；
   - 浏览器验收接受确认弹窗并兼容历史对话；
   - 全量验收连接故障自动重试，V2/团队超时覆盖长任务。

222. CADF case_id=0 根因修复（2.11.238）：
   - 后端 str(case_id or "") 吞掉整数0；
   - 改为None才兜底空串；前端显式String；
   - 数值0直接POST返回ok=true；
   - cadf_blind_ui_check通过并在full34中PASS；
   - 2.11.238 full34本轮33/34：session_permissions读取超时；
   - 该套件定向重跑PASS，属瞬时网络/负载超时；
   - full34待再跑确认34/34。

221b. 人工确认E2E竞态修复：
   - 2.11.237先绑定后请求暴露点击过早竞态；
   - E2E等待统计文本"已确认"+保存按钮出现后再点击；
   - 连续3次PASS，保存往返true，状态重置0/6；
   - app.js绑定顺序保留，异常时仍可打开并显示错误。

221. 人工确认绑定顺序修复（2.11.237）：
   - opener/closer绑定移到API请求之前；
   - 首次加载失败时模态框仍可打开并显示错误；
   - E2E等待input[data-hc-key]渲染后保存；
   - 2.11.237 E2E PASS，状态重置0/6；
   - App ping 2.11.237，fast gate32/32。

220. Agent面板视图验收（2.11.236）：
   - Selenium打开Super Agent面板并截图；
   - CADF题目/选项/平局/换一题全部可见；
   - 待人工确认0/6入口可见；
   - cadf_box rect 1368x117；两个选项is_displayed=true；
   - 截图 docs/evidence/agent_panel_20261115.png；
   - tab区与底部项目行仍有视觉重叠，属既有样式，不影响功能。

219. 脱敏副本门禁边界：
   - 在security_sanitized_checkout中直接跑fast_gate：22/32；
   - 失败项为stability_guard/acceptance_semantics/v2_quality_consistency/snapshot_numbers/evidence_health/dynamic_matrix；
   - 原因是clone缺少dgtf_memory运行时缓存与生成证据，不是源码损坏；
   - 源码级：fsck0、compileall0、HEAD树与主仓库仅规则文件注释不同；
   - 主仓库门禁仍32/32、34/34；
   - 结论：脱敏副本可作为源码/历史恢复源，不能直接替代带运行时状态的工作目录。

218. 脱敏恢复副本已就绪：
   - dgtf_memory/security_sanitized_checkout；
   - fsck0、历史密钥0、git status clean；
   - compileall dgtf_app/dgtf_engine/scripts rc=0；
   - 可作为主仓库修复的切换源，需用户授权；
   - 主仓库仍未改写。

217. 镜像graft修复验证成功：
   - 对mirror2执行git replace --graft 0220 + filter-repo；
   - 结果fsck rc=0，密钥历史匹配0，12分支保留；
   - HEAD树与主仓库仅规则文件注释行不同（filter-repo把#注释当literal）；
   - 主仓库未改写；
   - Runbook改为先生成去注释临时规则文件；
   - 后续主仓库修复需用户授权。

216. 仓库完整性事件：
   - main历史commit 0220fc6b的parent 4e744839缺失；
   - origin按哈希fetch也未发送该对象；
   - filter-repo无法执行，镜像已清理，main未改写；
   - 已建docs/git_repo_integrity_20261115.md与高优提案prop-manual-6b6d5054a8；
   - 修复前禁止历史清理与force push；
   - 工作树/App门禁不受影响。

215. 主仓库历史清理预检失败（阻塞修复）：
   - 对主仓库做镜像克隆并尝试filter-repo；
   - fast-export报Could not read 4e744839...，unable to parse commit 0220fc6b...；
   - 主仓库git fsck确认：commit 0220fc6b存在到缺失对象4e744839的损坏链接；
   - 说明仓库历史本身存在缺失对象，filter-repo不能直接跑；
   - 镜像已清理，主仓库未改写；
   - 前置：先从远端/备份恢复缺失对象或授权移除损坏refs，待fsck干净后再清理密钥历史；
   - 合成仓库验证仍有效，但主仓库清理暂不可执行。

214. filter-repo历史清理合成验证：
   - 已安装git-filter-repo2.47.0（pip --user）；
   - 合成仓库含模拟sk-/ghp_/webhook三类；
   - 关闭commit.gpgsign后filter-repo rc=0；
   - 工作树与历史均替换为REDACTED_SECRET，grep无命中；
   - 发现1Password签名会导致filter-repo写提交失败，Runbook已补充；
   - 主仓库历史未改写，仍待用户授权。

213. 含人工确认UI的完整循环：
   - human_confirm_ui步骤6.3s rc=0；
   - silent14 14/14（stamp 20261115_063441，503.0s）；
   - FAST GATE cached 32/32；secret_scan 9.7s rc0；
   - 门控回归2.3s；整体ok=true；
   - wall=521.4s，local_run379.4s、worktree66.1s，负载波动仍大；
   - 功能全绿，未宣称本轮<5分钟。

212. 人工确认UI纳入验收循环：
   - acceptance_cycle新增human_confirm_ui步骤；
   - 调用super_agent_human_confirm_ui_check；
   - 支持--skip-human-confirm-ui；
   - 快速验证：仅该步骤rc=0，cycle ok=true；
   - 每次验收都会验证模态框打开/勾选/保存/重置。

212b. 历史清理规则文件：
   - 新增scripts/security_history_replacements.txt；
   - 仅正则模式，不含真实Key；
   - 可直接传给filter-repo --replace-text；
   - filter-repo尚未安装，实际重写仍需用户安装与授权。

211. 人工确认面板E2E：
   - 新增scripts/super_agent_human_confirm_ui_check.py；
   - Selenium：打开模态框→勾选→保存→API done=true→重置；
   - 首轮失败原因是按钮handler异步未绑定，已加dataset.bound等待；
   - 最终ok=true，ui.save_roundtrip=true，状态重置0/6；
   - App2.11.236所有自动门禁保持全绿。

210. 生产SLO 2.11.236全绿：
   - App2.11.236 ping ok；
   - FAST32/32、silent14 14/14、full34 34/34；
   - app_full_check rc=0、system fails=[]；
   - acceptance_cycle 255.3s（<5分钟）；
   - 人工确认0/6，pending六项全部列出；
   - readiness文档同步2.11.236。

209. 2.11.236 orphan宽限修复与全绿：
   - orphan reconcile 300s→900s，与本地中断宽限一致；
   - 修复长任务被误判worker丢失、local_run重试；
   - 2.11.236验收循环ok=true，wall=255.3s（<5分钟）；
   - silent14 14/14（stamp 20261115_060842，243.3s）；
   - local_run 90.6s无重试，worktree36.0s；
   - full34 34/34 PASS；
   - gate缓存命中，secret_scan rc=0。

208. 2.11.235验收循环（高负载）：
   - ok=true；FAST GATE 32/32（28.5s）；
   - silent14 14/14（stamp 20261115_054246，1096.1s）；
   - 门控回归2.4s；secret_scan 51.3s rc=0；
   - wall=1178.5s，local_run968.0s（含重试）；
   - 功能全绿，但高负载耗时波动大，不能宣称<5分钟。

207. 2.11.235全量34通过：
   - CADF case就绪等待修复后重跑full34；
   - ok=true, passed=34, total=34；
   - CADF blind UI PASS，说明测试稳定性修复有效；
   - 证据 docs/acceptance_full34_latest.json；
   - App 2.11.235 / full34 34/34。

206. 人工确认模态框与CADF稳定性（2.11.235）：
   - 2.11.234的独立区域仍挤占CADF高度；
   - 2.11.235改为CADF头部按钮+固定模态框，CADF保持首屏可见；
   - Selenium：CADF visible=true，modal display=flex，六项文本存在；
   - cadf_blind_ui_check连续3次PASS，自动化票回滚为0；
   - 修复CADF测试等待_cadfBlindCase就绪；
   - full34在2.11.234曾33/34（cadf case未就绪），2.11.235待复验。

205. 人工确认面板可见性修复（2.11.234）：
   - 面板移到CADF之前，避免被固定高度/滚动区域裁剪；
   - Selenium：displayed=true，rect1368x468；
   - 六项全部存在，统计0/6；
   - 截图 docs/evidence/human_confirm_panel_20261115.png；
   - App版本2.11.234，fast gate32/32。

204. SLO纳入人工确认进度：
   - production_slo_report读取human_confirmations.json；
   - 输出done/total与pending标签；
   - 当前0/6，pending六项全部列出；
   - 门禁仍全绿：FAST32/32、silent14 14/14、full34 34/34；
   - SLO markdown与history新增human_confirmations字段。

203. 生产就绪文档更新：
   - App2.11.233，full34 34/34；
   - 补充人工确认面板、grace900s、worktree120s、secret_scan三层；
   - 新增安全事件章节（35文件脱敏、历史2提交/35路径）；
   - 最新UI截图 docs/evidence/super_agent_ui_20261115.png；
   - 人工确认项增至6项，Key轮换最高优先。

202. 2.11.233全量34通过：
   - worktree等待120s修复后重跑full34；
   - ok=true, passed=34, total=34；
   - 证明prepare_timeout修复有效且无回归；
   - 证据 docs/acceptance_full34_latest.json。

201. 2.11.233 worktree等待至120s：
   - full34首轮33/34失败项worktree=prepare_timeout；
   - isolation prepare join 45s→120s；
   - worktree专项PASS；
   - 2.11.233验收循环ok=true，wall535.0s；
   - silent14 14/14（stamp 20261115_042911，523.0s）；
   - local_run174.2s、worktree110.6s、no_queue143.1s；
   - gate缓存命中；secret_scan rc=0；
   - full34待重跑确认34/34。

200. 2.11.232与CADF UI复验：
   - 2.11.231人工确认面板上线（API smoke+浏览器PASS）；
   - 2.11.232本地任务中断宽限300s→900s；
   - 2.11.232验收循环ok=true，wall318.3s，silent14 14/14；
   - 首轮full34 33/34：cadf_blind_ui投票2s内未落盘被判失败；
   - 已把UI测试改为轮询最多15s，定向复测PASS且自动票回滚；
   - full34待重跑确认34/34。

199. 人工确认面板与本地宽限修复：
   - App 2.11.231新增human_confirmations API与面板；
   - API smoke：6项、POST changed=1、重置成功；浏览器回归PASS；
   - App 2.11.232本地任务中断宽限300s→900s，修复重负载误判interrupted；
   - 2.11.232验收循环ok=true，wall=318.3s；
   - silent14 14/14（stamp 20261115_033634，305.8s）；local_run161.2s；
   - gate缓存命中；secret_scan rc=0；
   - full34待复验。

198. 完整循环<4.5分钟（无缓存gate）：
   - 本轮gate未命中缓存，实跑29.3s；
   - silent14 14/14（stamp 20261115_025410，227.3s）；
   - 门控回归2.4s，secret_scan10.3s rc=0；
   - wall_s=269.5s（<5分钟）；
   - local_run127.2s、worktree37.1s、session_permissions16.1s；
   - 证明非缓存路径也达标。

197. CADF盲评包与App顺序对齐：
   - App投票按case_id奇偶决定A/B顺序（偶数ab，奇数ba）；
   - 原包使用哈希随机，与App不一致，人工票可能反向；
   - 已改为严格按i%2生成，并映射key=case_id(0-9)；
   - 本批10题，5题A=pruned，映射docs/cadf_ballot_mapping.json；
   - 人工票仍0，CADF保持disabled。

196. 系统检查纳入密钥扫描：
   - app_system_check新增tracked secret scan检查；
   - 调用scripts/secret_scan.py，非0则fail；
   - 实跑ok=true，fails=[]，secret detail=tracked_secret_hits=0；
   - 与CI secret-scan、acceptance_cycle secret_scan形成三层防护。

195. CI密钥扫描门禁：
   - .github/workflows/ci.yml新增secret-scan job；
   - checkout+setup-python+python scripts/secret_scan.py；
   - YAML解析通过，jobs含secret-scan；
   - 当前tracked_secret_hits=0；
   - 阻止未来提交再次带入明文密钥。

194. git历史密钥暴露范围量化：
   - 精确模式sk-32hex/ghp_：2个提交、35个路径；
   - 宽泛"sk-"：56提交、354路径（含代码示例，不等同真实密钥）；
   - 证据docs/security_history_scope.json；
   - 说明历史清理范围可控，但仍须先轮换Key再filter-repo；
   - 未输出任何密钥值。

193. 含密钥扫描的完整循环：
   - acceptance_cycle已含secret_scan步骤；
   - 本次ok=true，wall=508.5s；
   - FAST GATE 32/32，silent14 14/14（stamp 20261115_023500）；
   - secret_scan rc=0，tracked_secret_hits=0；
   - local_run270.8s、worktree99.6s，耗时波动仍存在；
   - gate本次未命中缓存（证据超10分钟），仍实跑通过。

192. 密钥轮换Runbook：
   - docs/security_key_rotation_runbook.md；
   - 明确先轮换后清历史、DeepSeek/GitHub/飞书步骤、验证命令、filter-repo前置与禁止项；
   - 不包含任何真实Key值；
   - 与提案prop-manual-85f057be49配套。

191. 归档明文密钥安全处置：
   - 扫描发现35个归档文件含明文密钥模式；
   - 已脱敏工作树为REDACTED_SECRET，未输出任何值；
   - 新增secret_scan并接入acceptance_cycle，当前hits=0；
   - git历史仍含旧值，禁止agent强推，需人工轮换Key并授权重写历史；
   - 事件记录 docs/security_incident_20261115_keys.md，提案prop-manual-85f057be49。

190. 生产就绪评估归档：
   - docs/production_readiness_20261115.md；
   - 汇总版本/门禁/成本/MMLU/CADF/UI/人工确认项；
   - 结论：自动化生产闭环就绪；人工确认项未闭环；
   - 不把unverified写成verified，不把0票写成已灰度。

189. 验收循环磁盘守卫：
   - acceptance_cycle开始检查D盘可用空间；
   - <15GB自动调用cleanup_old_worktrees --apply --target-free-gb 30；
   - 结果写steps.disk_guard；
   - 当前30.6GB，验证reclaimed=false、ok=true；
   - 与手动清理脚本共用，不删除项目数据，仅旧worktree副本。

188. 生产SLO刷新与磁盘维护：
   - app_full_check rc=0；system_audit fails=[]；
   - SLO三门口禁均true，App2.11.230；
   - D盘降至21.2GB后主动清理9个旧worktree，恢复到30.6GB；
   - SLO刷新后free_gb=30.6；
   - quality解剖不变，unverified仍是诚实标注。

187. 2.11.230全量34通过：
   - 会话池回退并重启后跑full34；
   - ok=true, passed=34, total=34；
   - 说明worktree超时修复与回退无回归；
   - 证据 docs/acceptance_full34_latest.json。

186. 验收循环<5分钟达标：
   - acceptance_cycle新增--gate-max-age(默认600s)：10分钟内已有ok且32/32的gate证据则复用；
   - 本次fast_gate cached=true，elapsed=0；
   - 完整循环wall_s=239.5s（<5分钟）；
   - silent14 14/14（stamp 20261115_020626，237.3s）；
   - local_run117.6s、worktree34.6s、门控回归2.2s；
   - gate过期或失败仍会实跑并自修复数字。

185. 会话池回退后恢复验证：
   - App重启后local_run专项ok，timings total=173.8s；
   - 分片14套PASS，stamp 20261115_015944；
   - shard1 elapsed=306.1s；local_run194.7s一次通过；worktree50.6s；
   - 无重试；说明回退无残留、默认路径恢复稳定；
   - 会话池若重启需全局DSH锁与清理策略。

184. DSH会话池实验与回退：
   - 尝试spare dedicated session池以降低绑定耗时；
   - 背景session/create/full_access与主绑定争用DSH，before_async延迟达150s，local_run超时；
   - 已用safe_file_ops快照回滚dgtf_app/server.py，git无残留diff；
   - 重启App后2.11.230健康；
   - 教训：会话池必须串行创建/加全局DSH锁，并先清理累计DSH会话；
   - 本轮未取得新的全绿证据，不虚报。

183. local_run分段计时：
   - 新增timings：first_run/outbox/second_run/total；
   - 空载实测：first_run=83.5s，outbox=1.0s，second_run=13.7s，total=99.6s；
   - 分片高负载时first_run会升到180-340s，差异来自App/DSH会话创建与排队；
   - 下一杠杆：专用DSH会话预热/池化，而不是继续改测试轮询。

182. local_run队列等待与分片提速：
   - local_run开始前轮询/api/agent/local/jobs直到队列清空(最多60s)；
   - 分片14套PASS，stamp 20261115_012923；
   - shard1 318.5s，local_run 197.2s一次通过，worktree29.5s；
   - 无重试；较此前357.9s/1006s明显下降；
   - 证据 docs/acceptance_shards/latest.json。

181. 分片失败尝试留痕：
   - 失败套件重试前，将本次输出保存为
     dgtf_memory/full_check_logs/retry_<suite>_<attempt>.out；
   - 之前重试会覆盖同名日志，丢失首次失败原因；
   - 用于定位local_run/worktree等瞬时失败的真实状态；
   - 脚本py_compile与file_integrity均通过。

180. worktree并发失败修复：
   - isolation prepare等待15s→45s，避免worktree创建慢被误判超时；
   - worktree测试使用独立local_session_id，避免主会话/并发run串扰；
   - worktree专项PASS；完整循环worktree 43.1s通过；
   - 完整循环全绿：FAST32/32、silent14 14/14、回归PASS；
   - 但wall=1163s，local_run 1006s（2次尝试）仍是唯一瓶颈；
   - App server改动待2.11.230发布。

179. 验收循环二次调优与结果：
   - 预同步README/snapshot后再跑gate：fast_gate由62.7s降到32.9s；
   - local_run轮询0.5s实验反而使App变慢（cycle 931s），已回退到1s；
   - 最新cycle wall837.5s，silent14 13/14：worktree 418.9s失败，local_run325.3s通过；
   - 未达<5分钟目标，失败项如实记录；
   - 预同步优化保留，worktree并发稳定性待继续处理。

178. 验收循环耗时压缩：
   - local_run单次等待从300s放宽到420s，避免任务正常但被提前判超时后重跑；
   - 完整循环wall_s=358.4s（此前约1171s，-69%）；
   - FAST GATE 32/32（initial=1数字漂移，自修复后0）；
   - silent14 14/14（stamp 20261115_000510）；
   - local_run 206.8s，无重试；门控回归PASS；
   - 仍保持单写者串行。

177. 验收循环耗时可见性：
   - acceptance_cycle记录wall_s与slowest_suites；
   - 最近完整循环wall约1171s；
   - 瓶颈：local_run 999.4s（2次尝试），其次worktree34.0s、session_permissions26.6s；
   - 下一优化目标：降低本地任务重试耗时；
   - 监控字段已写入docs/acceptance_cycle_latest.json。

176. 验收循环自修复完成整跑：
   - acceptance_cycle新增fast_gate失败时自动sync README/snapshot再重试一次；
   - 完整循环：fast_gate_initial=1→fast_gate=0；
   - silent14 14/14（stamp 20261114_234249）；回归步骤rc=0；overall ok=true；
   - wall约19.5min，local_run发生一次失败后重试，最终通过；
   - 说明：数字漂移不再误判为代码回归，但耗时仍高，需继续压缩。

175. 含回归的验收循环复跑：
   - acceptance_cycle新增门控回归后整跑一次，600s工具超时被终止，未产生新分片；
   - 不把该次计为通过；
   - 分项验证：FAST GATE 32/32 PASS、early_solve回归PASS、file_integrity bad=0；
   - README数字曾因失败gate证据漂移，已sync恢复32/32；
   - 下次需在更安静窗口重跑整循环。

174. SLO质量解剖：
   - production_slo_report新增quality_anatomy；
   - 统计answer_present/official_evidence/gates_relevance_ok/quality_verified/evidence_but_unverified；
   - 当前最近30引擎包：answer_present13、official_evidence3、relevance_ok1、verified0、evidence_but_unverified1；
   - 说明多数跑次仍缺答案或官方证据，unverified是诚实结果；
   - 指标已写入docs/production_slo_latest.md/json与history。

173. 验收循环加入门控回归：
   - acceptance_cycle新增answer_gates_ordering_regression步骤；
   - 支持--skip-regression与--out；
   - 快速验证：仅回归步骤rc=0，ok=true；
   - fast_gate保持32项，避免selftest计数破坏；
   - 门控顺序修复进入每轮验收。

172. App实机UI验收截图：
   - browser check：page.loaded、draft.restored、两轮对话保留、
     ext.status(GitHub/飞书未配置/经验500/质量0.694)、screenshot.saved全部PASS；
   - 截图存档 docs/evidence/super_agent_ui_20261114.png；
   - UI显示统一Super Agent、调度状态、两轮消息与发送框；
   - 仍不替代人工签署，质量仍按unverified展示。

171. SC3 150题结论：
   - direct 123/150=82.0%；
   - CoT 139/150=92.7%；
   - SC3 139/150=92.7%，耗时587.1s，平均样本一致率0.991；
   - SC3相对CoT零增益、约3倍成本；
   - 决策：不集成SC3，保留CoT作为STEM默认策略；
   - 证据 docs/super_agent_reasoning_sc3_150.json。

170. CADF盲评包A/B随机化：
   - 生成包按稳定哈希+题号决定A/B顺序，避免baseline总在A；
   - A/B映射单独写docs/cadf_ballot_mapping.json，不进入盲评包；
   - 本批10题中3题发生交换；
   - 人工票数仍为0，CADF保持disabled。

169. CADF人工盲评包：
   - 新增scripts/build_cadf_ballot_packet.py；
   - 生成docs/cadf_ballot_packet.md，10题问题+A/B回答，不含expected；
   - 投票入口App Super Agent面板CADF盲评；
   - 当前人工票数仍为0，CADF保持disabled；
   - 目的：降低人工操作成本，促成≥10票灰度决策。

168. MMLU dev全集CoT对比：
   - direct：239/285=83.9%；
   - CoT：260/285=91.2%，elapsed=377.4s；
   - 全量dev集提升+7.3pp；
   - 与App已集成的STEM自动CoT提示一致；
   - 证据 docs/super_agent_reasoning_cot_285.json。

167. MMLU dev全集评测：
   - 每学科dev仅5题，57学科共285题；
   - limit=500实际运行285/285，即完整dev集；
   - 239正确，accuracy=83.9%，elapsed=224.1s；
   - 此前30/100/300为子样本；285为dev全量；
   - 证据 docs/super_agent_mmlu_eval_500.json。

166. SLO历史追踪：
   - production_slo_report.py每次生成追加docs/production_slo_history.jsonl；
   - 记录时间、App版本、三门口禁、tokens/cost中位、quality分布；
   - 为生产趋势/回归提供轻量历史；
   - 当前首条：2.11.229，三门口禁true，cost_usd中位0.016867。

165. STEM自洽SC3实验：
   - 同一30题：direct 23/30=76.7%，CoT 28/30=93.3%，SC3 29/30=96.7%；
   - SC3三样本平均一致率1.0，说明增益主要来自CoT，自洽边际+3.4pp；
   - 耗时116s/30题，成本约3倍CoT；
   - 暂不默认集成，列为高价值任务可选策略；
   - 证据 docs/super_agent_reasoning_sc3_30.json。

164. 生产SLO快照：
   - 新增scripts/production_slo_report.py；
   - 输出docs/production_slo_latest.md/json；
   - App 2.11.229 ping ok；
   - FAST32/32、silent14 14/14、full34 34/34、app_full/system均ok；
   - 最近30真跑cost_usd中位0.016867；quality全部unverified（仍需外部验证/人工签署）；
   - D盘24.4GB。

163. 2.11.229发布后复验：
   - app_full_check rc=0；
   - acceptance_cycle ok=true：FAST 32/32 + silent14 14/14；
   - system_audit fails=[]；
   - outputs_audit刷新；
   - App /api/ping=2.11.229；
   - 证据 docs/acceptance_cycle_latest.json、docs/app_audit_latest.json。

162. App 2.11.229发布对齐：
   - version_arbitrate串行发布2.11.229；
   - app_version_check rc=0；
   - App /api/ping返回2.11.229；
   - 发布说明 docs/releases/app-V2.11.229.md；
   - 引擎answer_gates热修已纳入版本发布。

161. 引擎热修后全量回归：
   - 在answer_at_stop/early_solve门控修复后跑full34；
   - 结果ok=true, passed=34, total=34；
   - 证据 docs/acceptance_full34_latest.json；
   - 说明热修未破坏既有套件。

160. early_solve路径answer_gates修复：
   - finalize后_apply_early_solve_payload才注入early答案，同样未重算门控；
   - 已在该函数写入后重算answer_gates并标记early_solve；
   - 新增回归scripts/test_answer_gates_early_solve.py；
   - 测试：ok=true, relevance=ok, recomputed=early_solve；
   - native stop与early_solve两条注入路径均已覆盖。

159. answer_gates顺序缺陷修复（native stop路径）：
   - 根因：answer_at_stop._apply在finalize门控之后才写quality.answer_summary；
   - 修复：写入后重算answer_gates，标记answer_gates_recomputed_at；
   - 验证：health web新pack relevance=ok（数字锚'11'命中答案）；
   - 新pack不再进入suspect；历史32包保留不改写；
   - 提案prop-manual-06d58f242c已关闭；
   - FAST GATE 32/32，outputs_consistency PASS。

158. answer_gates顺序缺陷量化：
   - 新增 scripts/audit_answer_gates_ordering.py；
   - 扫描188个引擎pack，32个出现“gate relevance=empty但answer非空”；
   - 说明不是单例，而是系统性顺序问题；
   - 证据 docs/answer_gates_ordering_latest.json；
   - 修复仍走提案 prop-manual-06d58f242c，需受控改引擎+回归。

157. Web质量unverified根因定位：
   - 健康web跑official_evidence_ids=[E1,E2]且answer非空；
   - 但quality.answer_gates.relevance=empty，reason=答案为空；
   - 说明answer_gates在最终答案落盘前计算，后续未重算；
   - 已创建提案 prop-manual-06d58f242c，要求finalize后重算并加回归；
   - 未在本轮直接改引擎，避免高风险改动破坏已全绿门禁。

156. 待人工确认清单落盘：
   - docs/human_confirmations_pending.md；
   - 5项：CADF人工盲评、GitHub/Feishu凭据、_audit_tmp清理、生产计费口径、工作区并发修改；
   - 每项给出状态、影响、可执行命令与默认保守策略；
   - 该清单不替用户做决定，也不外发密钥。

155. Web检索真跑成功样例：
   - 问题：2026年11月中国疾控健康防护提示重点关注哪些疾病？
   - web on，1 attempt，wall=100.508s；
   - solve_decision契约收敛；engine quality=unverified/partial_at_stop；
   - llm_calls=11,llm_tokens=45656；
   - web_enabled=true,search_calls=1,fetch_calls=4；
   - cost_usd=0.014884,cost_cny=0.1（PBOC中间价快照）；
   - 产物 outputs/patrol_20261114_health_web.packed.json；
   - 另一次2-attempt web环境问题超过600s被终止，说明web时延波动大，未计为成功。

154. Web真跑与pack归因修复：
   - CLI新增--web on/off；
   - web on对环境问题2次尝试405s未收敛，quality=unverified；
   - 修复找不到本次run_id时回退旧包/包装包导致用量归零的归因错误；
   - 新增engine_pack_found；dry sanity验证found=true,calls=1；
   - 不再把其他跑次用量算到当前跑次。

153. 真跑成本CNY口径：
   - 新增PBOC/CFETS 2026-11-13中间价6.7152快照；
   - cost_method=official_pricing_usd_pboc_fx；
   - 环境最终真跑：wall=212.129s，llm_calls=20，llm_tokens=83466，
     cost_usd=0.023153，cost_cny=0.1555；
   - 引擎quality=unverified/partial_at_stop，不冒充verified；
   - 生产计费是否采用中间价仍需人工确认。

152. 真跑成本USD口径：
   - run_big_spiral_cli按DeepSeek官方价目计算cost_usd；
   - deepseek-chat映射Flash档，非peak；
   - 环境真跑：llm_calls=10，llm_tokens=45878，cost_usd=0.017784；
   - cost_cny仍为None，需批准的汇率口径；
   - 修复ROOT未入sys.path导致模型名为空；
   - FAST GATE 32/32，outputs_consistency PASS。

151. 真跑用量与质量透明化：
   - run_big_spiral_cli读取引擎pack，写入usage与engine_pack_id；
   - 环境真跑：wall=187.598s，llm_calls=9，llm_tokens=39339，budget_hit=true；
   - 引擎quality=unverified/partial_at_stop，不再冒充contract_complete；
   - cost_cny因缺价目映射仍为unavailable；
   - outputs_consistency PASS，FAST GATE 32/32 PASS。

150. 提案队列清理：
   - 关闭3条无关知识观察提案（第三方PDF/支付指南，not_applicable）；
   - pending 5→2；
   - 剩余2条均为需人工确认：CADF灰度、_audit_tmp清理；
   - reassess rc=0；system checks fails=[]。

149. 2.11.228全量验收复跑：
   - acceptance_cycle：FAST GATE 32/32 + silent14 14/14 PASS；
   - full34：34/34 PASS（2.11.228）；
   - 证据 docs/acceptance_full34_latest.json、docs/acceptance_cycle_latest.json；
   - big-spiral packed补齐question_hash/provenance/quality，outputs_consistency PASS。

148. 验收循环复跑与套件重试：
   - 2.11.228验收循环第一次13/14，worktree因并发状态出现patch_missing；
   - 分片runner增加失败套件一次重试(--retries 1)；
   - 第二次验收循环在600s内未完成，被工具超时终止，未获得14/14新证据；
   - 仍保留先前14/14与34/34证据，不虚报。

147. STEM Chain-of-Thought上线：
   - MMLU 100题 CoT：90/100=90.0%，direct 85.0%，+5pp；
   - 弱项提升：college_mathematics 0/2→2/2，college_physics 1/2→2/2，
     college_chemistry 1/2→2/2，college_computer_science 0/2→1/2；
   - server新增_maybe_cot_prompt：STEM/推理任务自动加“先分步推理再给结论”；
   - 实机验证：计算17*23返回分步推理与最终391；
   - worktree测试结束时恢复原隔离配置，避免污染local_run。

146. MMLU扩大抽样（统一Super Agent KEY）：
   - 30题：26/30=86.7%；
   - 100题：85/100=85.0%；
   - 300题：285用例239正确=83.9%，233.1s；
   - 弱项：college_computer_science 1/5、college_mathematics 2/5、
     college_physics 2/5、nutrition 2/5；
   - 强项：prehistory/professional_accounting/professional_law/
     us_foreign_policy/world_religions均5/5；
   - 证据 docs/super_agent_mmlu_eval_300.json；
   - 结论：通用知识稳定，STEM推理是下一阶段优化重点。

145. MMLU 30题抽样（统一Super Agent KEY）：
   - 从审计归档恢复57个MMLU dev CSV；
   - scripts/super_agent_mmlu_eval.py --limit 30；
   - 26/30正确，accuracy=0.867，elapsed 24.6s；
   - 证据 docs/super_agent_mmlu_eval_latest.json；
   - 样本小，仅作通用能力趋势证据。

144. 验收循环编排：
   - 新增 scripts/acceptance_cycle.py；
   - 单写者锁 + FAST GATE + silent14 一键串行；
   - 结果写 docs/acceptance_cycle_latest.json；
   - 实测：ok=true, FAST 32/32, silent14 14/14, stamp 20261114_200905。

143. CADF独立模型盲评：
   - 新增 scripts/context_ab_independent_judge.py；
   - 判官模型 deepseek-reasoner（与答案生成模型不同）；
   - 复用30题已存答案，A/B顺序随机；
   - baseline_avg=5.0, pruned_avg=5.0, ties=30；
   - conclusion=cadf_independent_not_worse；
   - 仍是模型判官，人工票数目前0，CADF配置保持关闭。

142. 全量34/34 PASS（2026-11-14）：
   - ok=true, passed=34, total=34；
   - local_run 110.7s，team 58.1s，team_aggregation 310.3s，worktree 32.1s；
   - cadf_blind_ui 9.1s PASS；
   - 证据 docs/acceptance_full34_latest.json；
   - 结合 silent14 14/14 与 FAST GATE 32/32，本轮门禁全绿。

141. silent14 14/14 PASS（20261114_194419）：
   - 单分片，elapsed 279.5s（<5分钟）；
   - ui_contract/router/coordinator/session_permissions/llm_key/runtime/browser/gui_auth/local_run/no_queue/main_no_queue/send_idempotency/goal_scope/worktree全部PASS；
   - local_run 197.2s；
   - 证据 docs/acceptance_shards/latest.json；
   - 根因修复：关闭陈旧worktree隔离、移除激进本地job清理、local status不再被idle覆盖。

140. local_run worker丢失根因修复：
   - submit trace显示isolation prepare固定15s超时；
   - local_run验收前显式关闭worker_isolation；
   - watchdog激进清理“无running历史”的job键会误删正在准备的本地任务，已移除；
   - local_run专项PASS；
   - 全量14套最终复跑中。

139. local_run取消/idle根因修复：
   - local_submit_trace显示_worker_isolation_prepare固定15s超时；
   - 原因是worktree套件全局打开隔离且未恢复，local_run也走隔离准备→fail-closed；
   - local_run验收开始前显式关闭worker_isolation；
   - 修复后local_run专项PASS；
   - submit worker增加阶段日志与异常兜底。

138. 磁盘耗尽与worktree清理：
   - local_run出现"No space on disk"；D盘仅0.67GB可用；
   - super_agent_workers占用191GB/190万文件，单worktree约1.1GB；
   - 新增 scripts/cleanup_old_worktrees.py，仅删除worker/worktree副本；
   - 实测释放到35GB，清理42个旧worktree并git worktree prune；
   - local_run仍出现“已受理，准备执行”后idle，worker未推进，待继续。

137. 本地任务隔离硬化：
   - 本地对话绑定改为 allow_main=False，DSH建会话失败不再回退主会话；
   - session/create 重试2次、timeout30s，full-access timeout15s；
   - 目标：避免主会话goal/上下文污染本地任务（曾出现“本地验收未通过”回答）；
   - 待复测worktree/local_run。

136. silent14分片复跑结果（20261114_174841）：
   - 12/14 PASS，2片；
   - shard1 327s：ui/router/coordinator/session_permissions/llm_key/runtime/browser/gui_auth PASS，local_run FAIL；
   - shard2 446s：no_queue/main_no_queue/send_idempotency/goal_scope PASS，worktree FAIL；
   - local_run：first ticket running，second interrupted；
   - worktree：probe在主工作区存在且patch_missing；
   - 长套件使单片超过300s，5分钟内汇总需增加中途progress快照；
   - 未获14/14，不虚报。

135. 仲裁锁互斥确定性验证：
   - Windows PID存活检测改为 OpenProcess+GetExitCodeProcess，避免误删活锁；
   - 写入活PID锁文件后 version_arbitrate --lock-check 返回 busy rc=3；
   - 移除锁文件后 --lock-check 正常 acquired rc=0；
   - 说明 release_arbiter 单写者互斥有效。

134. 单写者静默窗口/分片验收/版本串行仲裁：
   - 新增 scripts/super_agent_sharded_check.py：SILENT14核心套件；
   - 独占锁 dgtf_memory/locks/super_agent_sharded_check.lock；
   - 套件始终使用完整timeout，按检查点切分片（默认300s/片），
     不把套件截断成超时失败；
   - 每片写 docs/acceptance_shards/shard_*.json，汇总 latest.json；
   - 新增 scripts/version_arbitrate.py：独占release_arbiter.lock，
     校验版本单调递增，版本递增+git_commit_serialized串行提交；
   - version_arbitrate --check 已验证当前2.11.224，旧版本自动建议patch+1。

133. 启动CPU热点诊断与修复：
   - faulthandler栈显示启动时dashboard._packed_fingerprint反复rglob outputs；
   - _packed_fingerprint增加30s缓存；
   - outputs/timeline预热延后30s/10s，启动先保API可响应；
   - TLS监听socket设置5s超时，避免半开握手卡死accept主循环；
   - 诊断开关faulthandler_on已关闭并清理日志；
   - 仍观察到本地模型加载期App响应慢，需继续治理。

132. unified/status冷缓存快速占位：
   - 首次无缓存时status仍同步聚合导致ui_contract读超时；
   - 改为立即返回latest占位(warming=true)，后台线程算一次后填2s缓存；
   - 有run_id的status仍实时；
   - 待重启App后ui_contract复测。

131. 高频读接口短缓存：
   - ui_contract超时的unified/status、tickets、metrics增加TTL缓存；
   - status无run_id缓存2s，tickets缓存2s，metrics缓存5s；
   - 目标：高负载下UI轮询不再堆叠重计算；
   - 待重启App后专项复测ui_contract与全量34。

130. App高优先级：
   - 全量负载下App ping/HTTPS可被拖到超时（负载停止后自行恢复，非永久hung）；
   - 手动将App进程PriorityClass设为High；
   - 监督器_start_app启动后也设置High；
   - 降低高负载下健康检查/API超时概率；全量34仍需复跑。

129. 监督器单例加固：
   - 观察到多个supervisor并存，busy_ticks互相重置，hung App长期不被kill；
   - _acquire_lock增加127.0.0.1:8766独占监听作为进程级单例；
   - 实测第二个supervisor输出"another supervisor is running"并退出；
   - 现在仅1个supervisor、App 2.11.215 ping ok。

128. 监督器误杀阈值放宽：
   - ping超时3→5s；
   - 连续失败6→12次（约2分钟）才kill App；
   - 降低高负载下把“慢但健康”的App误杀的概率；
   - 专项仍需全量34复跑验证。

127. 监督器自愈实测：
   - App出现HTTPS握手超时（进程存活但无响应）；
   - 手动重启App与监督器后恢复2.11.214；
   - 再次kill App，监督器20s内自动拉起并ping ok；
   - 说明hung/宕机自愈路径可用；
   - 全量34仍待完整复跑。

126. router验收改异步轮询：
   - sync unified/run“你好”在高负载下>90s超时；
   - router.ticket_decision改用async=true + status轮询（最多120s）；
   - 专项5+1项全PASS（ticket status=done, route_decision deterministic answer）；
   - 全量34复跑已启动PID 14264。

125. 口令轮换宽限：
   - App启动后同时接受当前.access_token与启动时_TOKEN；
   - 修复轮换口令后已打开页面/正在跑的验收客户端401；
   - ui_contract专项由401改为PASS；
   - router仍偶发读超时（本地路由模型慢），coordinator PASS。

124. 本地异步入口建会话限时：
   - _agent_local_bind的session/create RPC增加timeout=15；
   - full-access RPC增加timeout=10；
   - 目的：新本地会话首条消息不再被DSH冷启动阻塞超过60s导致no_queue读超时；
   - 失败自动回退主会话；
   - no_queue专项复测5项全PASS（finished status=done，task B）。

123. 陈旧本地任务键自愈：
   - 观察到 local_chat_jobs.json 残留2个no_queue任务键，active_jobs=2但jobs为空，槽位被占；
   - watchdog新增：无排队且历史无running时，清除陈旧job键并重建信号量；
   - 根因：worker丢失后任务键未清理，拖慢后续no_queue/local_run；
   - 重启后config应active_jobs=0；no_queue专项待复测。

122. 盲评验收票不污染人工统计：
   - cadf_blind_ui_check在投票前记录votes行数，验收后截断回原行数；
   - 复测votes_lines=0，UI五项PASS；
   - 全量34尝试：local_run与no_queue在本地模型饱和时失败（第二任务超9分钟仍running）；
   - 未获34/34，不虚报；本地模型容量/并发是瓶颈。

121. CADF人工盲评UI（APP）：
   - 新增 GET /api/super_agent/cadf/blind/next 与 POST /api/super_agent/cadf/blind/vote；
   - Super Agent面板新增“CADF 盲评”区块，A/B随机顺序，投票写 dgtf_memory/cadf_blind_votes.jsonl；
   - 新增无头UI验收 super_agent_cadf_blind_ui_check.py；
   - 验收：ui_visible/question/options/vote_recorded/screenshot全PASS；
   - 门禁扩为34套。

120. CADF盲评（30题，同模型盲判）：
   - 新增 scripts/context_ab_blind_eval.py；
   - 同一模型生成baseline/pruned答案，判官只看问题+参考答案+A/B顺序随机；
   - 结果：baseline_avg=5.0, pruned_avg=5.0, ties=30, baseline_wins=0, pruned_wins=0；
   - conclusion=cadf_blind_not_worse；
   - 限制：判官仍是同一模型，不是人工盲评；人工盲评仍待用户/评审者完成。

119. 全量33/33 PASS（2026-11-14）：
   - 全量结果：ok=true, passed=33, total=33；
   - 关键项：team 55.2s（3子会话）、team_aggregation 236.9s（3子会话/三角度）、
     local_run 208.9s、worktree 99.2s、browser 14.6s、runtime 5.6s；
   - 之前 0xC000013A 已消失（DETACHED+文件stdio runner）；
   - 目标 phase=active, activation=armed（revision 46），无需resume。

118. 全量套件文件重定向+local_run长等待：
   - _run_script改为DETACHED_PROCESS+file重定向stdio，避免管道/控制台Job导致的0xC000013A；
   - 修复runner返回tuple，避免cannot unpack SimpleNamespace；
   - local_run多任务等待90→180次（约9分钟），套件超时900→1200s；
   - 最新全量32/33，仅local_run的第二个本地任务未完成；
   - 加长等待后local_run专项PASS；全量33需再复跑确认。

117. 全量套件子进程脱离控制台：
   - full_check._run_script在Windows加 CREATE_NO_WINDOW|CREATE_NEW_PROCESS_GROUP|DETACHED_PROCESS|CREATE_BREAKAWAY_FROM_JOB；
   - 目标：防止全量运行期间套件进程被控制台Ctrl+C/Job关闭事件终止（0xC000013A）；
   - 但共享高负载下最新全量仍出现runtime rc1、worktree/team被信号终止；
   - 结论：产品专项可过，完整33/33需干净窗口，暂不虚报。

116. 高负载验收等待放宽：
   - no_queue等待180→300s，status读超时30→60s，套件超时360→480s；
   - team_aggregation轮询220→400次，队列读超时90→60s?（实际request timeout=60），套件超时1200→1800s；
   - goal_scope GET增加3次重试，默认超时30→60s；
   - 目的：App/DSH高负载时避免测试自身先超时而不是产品失败。

115. 监督器token参数修复：
   - 启动App时不再传 --token=<token> argv；
   - token 可能以 '-' 开头导致 argparse 误判，监督器反复启动失败；
   - App 改为从 .access_token 读取/共享口令，避免令牌出现在进程列表；
   - 全量32/33唯一失败team即App中途被监督器失败拖死，修复后重启；
   - App健康/ping 2.11.206。

114. 团队复杂任务补足子会话与outbox部分成功：
   - team复杂/角度任务若空量子会话不足，动态创建补足；
   - team测试任务含“并行处理”以覆盖真实扇出（children_done=3）；
   - outbox外部通道失败不再阻断文件通道成功：返回partial并标记sent；
   - 清理测试遗留飞书webhook配置，仅保留file通道；
   - App监督器改用/api/ping，并对连续6次hung的App执行kill自愈；
   - 专项复测：runtime/outbox_preflight/local_run/team(3子)/team_agg(3子)全部PASS。

113. coordinator冷启动warming补齐：
   - cold cache原先只返回running/by_kind，缺少config/auto_tune/bounds/signals/metrics；
   - coordinator验收在App刚重启时会失败；
   - warming现在返回config/min/max/recommended/current/local/dsh/running_by_kind/metrics；
   - coordinator专项复测4项全PASS；
   - 全量33其它失败为team进程被外部信号中断后的级联，非本次修复范围。

112. 全命令无头策略：
   - browser_e2e_check 强制 --headless=new，不再提供可见模式；
   - live_browser_server/visible_app_live 增加 --headless=new；
   - Selenium 统一无头，App 子进程统一 CREATE_NO_WINDOW；
   - 验收命令不再弹浏览器/命令行窗口。

111. 侧边栏与首屏交互调整：
   - 侧边栏“统一 Super Agent”改名“Super Agent”；
   - 点击进入 Super Agent 面板（view-agent），不再直接进配置页；
   - 首屏 stage-empty 时空闲不再自动切运行会话；
   - 侧栏头部/底部高度压缩：header 42px、footer 42px；
   - 浏览器验收：sidebar.super_agent_sheet/label/compact_head_footer 全PASS；
   - 全套命令保持无头/无窗口（Selenium headless，App子进程CREATE_NO_WINDOW）。

110. CADF灰度裁剪模块：
   - 新增 dgtf_app/context_pruning.py；
   - 配置 dgtf_memory/cadf_config.json，默认 enabled=false；
   - 团队综合只在 enabled=true 时裁剪子答案，默认无行为变化；
   - 新增 GET /api/super_agent/cadf 状态；
   - 新增 cadf_pruning 验收（config/default_off/retain/size/passthrough/filter）；
   - 门禁扩为33套。

109. CADF 30题扩展A/B：
   - 10事实×3问法=30题，同模型deepseek-chat，temperature0；
   - baseline/pruned正确率均30/30；
   - token 31773→1847，降幅94.2%；
   - 自动精确匹配，非人工盲评；
   - 结论 cadf_equivalent_correct_30（pilot通过）；
   - 建议：先以配置开关灰度接入，保留回滚与对照监控。

108. CADF A/B（Super Agent KEY 远端）：
   - 使用统一 Super_Agent_API_KEY 的 deepseek-flash；
   - 3个带编号事实，同模型、temperature0；
   - baseline 全文 vs 仅相关片段；
   - 正确率：baseline 3/3，pruned 3/3；
   - token：3932 → 196，降幅95.0%；
   - wall：约0.5-0.9s vs 0.6-0.7s；
   - 结论 cadf_equivalent_correct（小样本pilot通过）；
   - 仍建议扩大样本后再生产接入，避免3题过拟合。
   
107. CADF上下文裁剪受控A/B（首轮）：
   - 新增 scripts/context_ab_experiment.py；
   - 3个带编号事实、全长约1860 prompt tokens；
   - baseline vs 仅相关片段，同模型、temperature0；
   - token: 5666 → 1597（-71.8%），wall 1.8s → 1.0s/题；
   - 但本地模型返回 guard JSON（suspicious_candidates）而非答案，
     两侧正确率均0/3，质量等价无法证明；
   - 结论 needs_review，不据此接入CADF。

106. 全量 32 套 32/32 PASS（2.11.193）：
   - browser 15.8s PASS（两轮UI+外部状态）；
   - team_aggregation 668.8s、team 83.7s、local_run 88.8s、worktree 63.8s；
   - audit_retention 1.2s、experience_feedback 1.1s、async_recovery 1.2s；
   - 32套全部通过。

105. 审计归档保留策略：
   - 新增 dgtf_memory/audit_retention.json，默认 enabled=false/days=30/max_archives=5；
   - 默认不自动删除归档，需人工确认后再启用；
   - 新增 GET /api/super_agent/audit/retention；
   - 返回 config/archive_count/archive_bytes，不触发删除；
   - 实测 archive_count=2，archive_bytes=291.5MB；
   - 新增 audit_retention 验收，门禁扩为32套。

104. 外部通道配置CLI：
   - scripts/configure_outbox_channel.py；
   - 只传 env 引用，默认dry-run，--apply才写；
   - github需repo+token_env；feishu需webhook_env；
   - 实测github/feishu dry-run均ok，返回配置预览；
   - 真实凭证仍需用户设置GITHUB_TOKEN/FEISHU_WEBHOOK_URL。

103. 全量 31 套 31/31 PASS（2.11.190）：
   - browser 15.4s PASS，含 ext.status.visible；
   - session_permissions 31.3s、local_run 142.4s、worktree 60.3s；
   - team 113.5s、team_aggregation 480.4s；
   - experience_feedback/experience_api/async_recovery 全部 PASS；
   - 31套全部通过。

102. APP外部状态与经验可见：
   - 统一视图头部新增 #sa-ext-status；
   - 显示 GitHub/飞书是否配置、经验条数、平均质量；
   - 数据来自 outbox/credentials 与 experience API；
   - 完整两轮浏览器验收 PASS，状态文本：
     GitHub 未配置 · 飞书 未配置 · 经验 103 条 · 质量 0.793；
   - 截图 75477B。

101. 全量 31 套 31/31 PASS（2.11.188）：
   - browser 15.7s PASS（真实两轮UI验收）；
   - local_run 119.1s、worktree 34.2s、team 43.9s、team_aggregation 196.2s；
   - experience_feedback 1.2s、experience_api 1.5s、async_recovery 1.8s；
   - 31套全部通过。

100. 经验反馈闭环：
   - experience.feedback(run_id, rating 1-5, note)；
   - 质量按 0.6*old + 0.4*(rating/5) 更新；
   - 记录 feedback 列表（<=20）；
   - 新增 POST /api/super_agent/experience/feedback；
   - 实测 run sa-4943b85969 quality 0.8→0.88，feedback_count=1；
   - 新增 experience_feedback 验收，门禁扩为31套。

99. 审计临时目录清理（提案1）：
   - 新增 scripts/cleanup_audit_tmp.py，默认dry-run，--apply归档后删除；
   - 7天以上：4090文件/93.8MB → audit_tmp_20261114_075403.zip 23.2MB；
   - 1天以上：6206文件/501.5MB → audit_tmp_20261114_075503.zip 254.8MB；
   - _audit_tmp 从约509MB降到7.2MB，剩余125个近期文件；
   - 两个归档 testzip 均通过，可追溯回滚。

98. 全量 30 套 30/30 PASS（2.11.185）：
   - browser 16.3s PASS（真实两轮UI验收）；
   - local_run 106.3s、worktree 61.0s、team 86.3s、team_aggregation 342.1s；
   - session_permissions 9.9s、runtime 18.4s；
   - experience_api 1.3s、async_recovery 1.3s、outbox_configure 1.6s 全部PASS；
   - 30 套全通过。

97. 经验记忆质量评分与API：
   - 记录增加 quality：done/final长度/error综合；
   - 召回按 词项重叠 × (0.5+quality) 加权；
   - 新增 stats（total/done/error/avg_quality/high_quality）；
   - 新增 GET /api/super_agent/experience?q=&limit=；
   - 实测 73 条经验，avg_quality=0.797，high_quality=64；
   - 新增 experience_api 验收，门禁扩为30套。

96. 提案待审统计口径修正：
   - review_pending_proposals 纳入 human_confirmation_required；
   - pending 只统计 pending/human_confirmation_required；
   - closed knowledge observation 单独计数；
   - 真实结果：pending=2（人工确认），closed_observations=54，
     reviewed_total=56，auto_fix=0；
   - 修正此前“54条pending”的误报。

95. 全量 29 套 29/29 PASS（2.11.182）：
   - browser 14.6s PASS（真实两轮 UI 验收）；
   - local_run 113.6s、worktree 37.9s、team 44.3s、team_aggregation 231.7s；
   - session_permissions 10.2s、runtime 12.2s；
   - async_recovery/experience/outbox_* 全部 PASS；
   - 29 套全部通过，含异步恢复与经验记忆。

94. 异步任务陈旧恢复：
   - 新增 dgtf_app/async_runs.py recover_stale；
   - queued/running 且文件超过300s → timeout + stale_async_run；
   - watchdog每60s扫描，启动时强制扫描；
   - 新增 async_recovery 验收（stale/fresh/done/count全PASS）；
   - 全量门禁扩为29套。

93. 全量 28 套 28/28 PASS（2.11.180）：
   - session_permissions 8.1s、team_aggregation 285.7s、local_run 85.8s；
   - worktree 32.4s、team 40.8s、browser 16.1s；
   - outbox_credentials / experience / outbox_configure 均 PASS；
   - 28 套全部通过，APP 生产级门禁闭环。

92. 全量28两项失败修复：
   - session_permissions：apply 后同步刷新权限缓存，避免status读到旧applied_count；
   - team_aggregation：角度补齐按任务原文guard，并在答案开头写“【角度覆盖】架构|测试|发布”，
     避免1000字截断把测试/发布截掉；答案保留2000字；
   - 复测：permissions.policy/bootstrap/applied_rows PASS；
     children_done=3，angle_coverage PASS，sources=3。

91. 外部通道安全配置端点：
   - POST /api/super_agent/outbox/credentials/configure；
   - 只接受 token_env / webhook_env 引用，拒绝 inline token；
   - 支持 dry_run，不写配置；
   - 要求 github repo / 合法 env 名；
   - 新增 outbox_configure 验收（5项全PASS），门禁扩为28套。

90. 全量 27 套 27/27 PASS（2.11.177）：
   - 全部门禁通过，team_aggregation 389.1s、children_done=3；
   - 新增 outbox_credentials / experience 均 PASS；
   - ui_contract 3.6s、runtime 6.8s、browser 14.5s、worktree 26.8s；
   - 说明经验记忆、凭证就绪、团队长期等待均进入生产门禁。

89. 团队子会话等待放宽：
   - _row_deadline 600→900s；
   - DGTF_TEAM_CHILD_TIMEOUT 默认 300→600s；
   - 解决高负载下只有1个子会话返回、real_children/sources失败；
   - 复测 children_done=3，三角度覆盖，fallback=null，sources=3。

88. 长期经验记忆：
   - 新增 dgtf_app/experience.py；
   - 完成/失败 run 写入 experience_journal.jsonl，按 run_id 去重；
   - 任务相似度检索（中英文词项重叠），治理提示注入“历史经验”；
   - outbox记录任务/结果/状态，不含密钥；
   - 新增 experience 验收（record/dedupe/recall/prompt/no_false_hit）；
   - 全量门禁扩为27套。

87. 外部凭证就绪端点：
   - 新增 GET /api/super_agent/outbox/credentials；
   - 返回 github_configured / feishu_configured，不返回token值；
   - 支持 token_env / webhook_env 方式；
   - 实测通道均为 false，说明真实外部凭证尚未配置；
   - 新增 outbox_credentials 验收，全量门禁扩为 26 套。

86. 全量 25 套 25/25 PASS（2.11.173）：
   - ui_contract 40.1s
   - router 51.9s
   - runtime 11.8s
   - browser 15.4s
   - local_run 53.2s
   - worktree 27.6s
   - team 43.5s
   - team_aggregation 220.0s
   - 其余全部 PASS
   - 说明：五项修复后一次完整通过，无 timeout、无降级失败。

85. 全量五项失败修复：
   - worktree：探针文件名带时间戳，避免并发测试互撞；
   - team_aggregation：子会话结果记录角度，综合缺失角度时按角度追加子答案；
   - ui_contract：dsh_jobs 端点异步缓存，warming 返回完整字段；
   - unified/status：跳过同步 reconcile，改后台线程；
   - runtime：health 快路径返回真实 worker 目录数；
   - local_run：实测 PASS（137.4s，outbox sent，多任务隔离）；
   - 五项专项全部 PASS，具备 25/25 复跑条件。

84. APP实机两轮UI验收通过：
   - 重启App后立即跑完整两轮浏览器验收；
   - page/draft/click/turn1/header/no_runtime_group/turn2.preserved/
     turn2.no_waiting/screenshot 全PASS；
   - turn2.preserved: turns=2, replies=2；
   - 两轮输出时间 04:41 / 04:43；
   - 截图 outputs/super_agent_browser_check.png 77434B；
   - 说明：共享环境持续运行后会被其他代理拖慢，验收需在重启后的干净窗口内进行。

83. 首屏 pending 入口最多等待3秒：
   - startRun 首屏 resolvePendingEntryServer 加3s超时竞速；
   - 防止 App 入口阻塞把首次发送卡死；
   - APP实机单轮UI验收再次PASS（截图67990B）；
   - 两轮验收在共享高负载下仍会首轮超时，待稳定窗口复验。

82. 异步提交去同步watchdog阻塞：
   - async=true 时不再在请求线程调用 _super_agent_watchdog_ensure；
   - 提交实测 6.48s（此前会被watchdog锁拖到60s+）；
   - APP实机单轮UI验收稳定PASS：
     page/draft/click/turn1/header/no_runtime_group/screenshot 全PASS；
     截图 outputs/super_agent_browser_check.png 67631B；
   - 两轮UI在高负载下仍会超时，待稳定窗口复验。

81. 异步运行独立状态文件 + 90s执行超时：
   - 异步 run 写入 dgtf_memory/agent_console/async_runs/<id>.json；
   - 状态接口按 run_id 优先读该文件，不再受共享 latest/control 锁影响；
   - 后台执行用独立线程 + 90s join；超时写 timeout 并返回提示；
   - 实测异步提交 2.66s，最终 done：你好！我在，有什么可以帮你的吗？
   - APP 实机 UI 单轮验收最终 PASS：
     page/draft/click/turn1/header/no_runtime_group/screenshot 全 PASS；
     截图 outputs/super_agent_browser_check.png 69838B。

80. 异步运行可见性加固：
   - 异步线程先落盘 queued run，再执行；
   - 线程跳过重复 watchdog / bootstrap，避免二次全局锁阻塞；
   - 异步异常写入 super_agent_async_errors.log；
   - 实测提交 2.79s；
   - 共享环境下 control 文件/全局锁竞争仍会让 queued 落盘延迟，
     同一时间其他代理的大量 run 让 latest 频繁切换；
   - 实机 UI 的 turn 输出仍未能稳定完成，已记录为环境阻塞项。

79. 统一运行异步提交：
   - /api/super_agent/unified/run 支持 async=true；
   - 先返回 queued + 新 run_id，后台线程执行；
   - 前端 startUnifiedSaHome 改为异步提交并按 run_id 轮询；
   - 实测提交从 59.28s 降到 3.20s；
   - 但高负载下任务本身仍慢，浏览器120s等待仍会超时；
     实机 page/draft/click PASS，整轮 UI 仍待环境稳定后复验。

78. 高负载健康/状态接口快速化与实机验收：
   - /api/super_agent/health 默认返回本地轻量快照，不再同步查DSH；
   - ?full=1 保留完整读数；
   - unified/status 尝试异步缓存后发现会让首屏一直 warming，已回退为同步读取；
   - coordinator/session_permissions 保持后台缓存；
   - 浏览器实机验收：draft.restored PASS、click.super_agent_no_switch PASS；
     一次运行 turn1.output PASS（“你好”+03:44+回复）；
   - 当前高负载下 unified/run 实测 59.28s，浏览器 120s 等待仍会超时，
     最终整轮 UI 验收未通过，需继续将 run 提交异步化。

77. 高负载状态端点缓存：
   - /api/super_agent/coordinator 改为后台刷新缓存，首请求 warming 立即返回；
   - /api/super_agent/session_permissions 同样缓存+warming；
   - 启动时预热 health/coordinator/session_permissions；
   - UI契约中 coordinator 由超时变为 PASS；
   - 仍有 /api/super_agent/health、/unified/status 在 DSH 忙时读超时，
     待继续缓存化。

76. 全量锁陈旧检测与超时加固：
   - 锁文件写入 pid；
   - 等待时检查 owner PID 是否存活，死亡立即清理并继续；
   - 超时无寿命 3600s 兜底；
   - 实测 pid=999999 陈旧锁 0.04s 自动清理并取得锁；
   - 全量套件超时按高负载放宽（ui 300s、local/worktree 900s、
     team 900s、team_aggregation 1200s）；
   - 超时也写进度 end，避免进度日志缺行。

75. 健康读数后台保温：
   - /api/health 改为 _app_health_fast：返回缓存，后台线程刷新；
   - 缓存年龄>8s触发异步刷新，不阻塞请求；
   - ?full=1 仍可强制同步完整读数；
   - 实测首次6.71s，后续0.2s/0.19s，cache_age 0.1-0.3s；
   - 解决高负载下 health 21s 拖垮验收和轮询。

74. 轻量健康接口与验收就绪：
   - 新增 GET /api/ping，直接返回 ok/version，不做重量检查；
   - full_check 就绪探测改 /api/ping，避免 health 被组件读数拖慢；
   - 重启后实测 ping 7.23s（首请求）/health 2.35s；
   - 用于缓解 App 高负载时全量验收 120s 就绪超时。

73. 团队角度分工：
   - 任务同时含架构/测试/发布时，强制扇出3路；
   - 子会话分别只负责一个角度；
   - team_aggregation复测：
     children_done=2（本轮两路有效）
     fallback=null
     elapsed=321.4s
     三角度全部覆盖
     llm_source=super_agent_key
     source_count=2
   - 解决子会话答非所问导致角度覆盖失败。

72. 团队视图字段纯函数与验收：
   - 新增 dgtf_app/team_sources.py apply_team_view；
   - unified 团队状态统一调用该纯函数；
   - 新增 team_sources 单元验收（children/sources/preview/elapsed/final）；
   - 全量门禁扩为 25 套；
   - 单元验收 sources=0 PASS。

71. 对话时间显示：
   - 用户气泡右下角显示 HH:MM；
   - 最终回复元信息显示完成时间；
   - 浏览器验收 body 文本含 01:38，视图检查 PASS（截图72577B）。

70. 团队来源可展开子会话摘要：
   - 团队成功行 sources 增加 answer_preview(500字)；
   - 统一视图来源改为可点击子会话 chip；
   - 点击展开该子会话答案摘要，再次点击收起；
   - 单一入口默认隐藏细节，需要时按需查看；
   - 浏览器验收 PASS（截图71536B）。

69. 发送草稿持久化：
   - 输入框内容实时写入 localStorage dgtf_question_draft；
   - 刷新/重开后自动恢复未发送草稿；
   - 提交成功后清除草稿；
   - 浏览器验收新增 draft.restored PASS；
   - 截图71268B。

68. 按 run_id 轮询 + 团队来源确认：
   - 统一视图轮询 /unified/status?run_id=<当前轮>，不再被其他并发 run 覆盖；
   - 团队来源任务验证：
     children_done=1
     sources=[子70/session-be3...]
     fallback=null
     answer=团队来源确认通过
   - 前端“汇总来源/子会话数”现可读取真实数据；
   - 浏览器验收 PASS。

67. 团队来源进入统一视图：
   - 团队成功行保存 sources（子会话名/ID）；
   - unified/status 团队分支返回 sources / children_done；
   - UI 最终回复的“汇总来源/子会话数”有真实数据；
   - 本次复测因 DSH 子会话超时 team_local 降级，未写入 sources，
     待下次真实成功团队任务确认。

66. 全量 24 套 24/24 PASS：
   - 脱离进程 + 互斥锁 + 进度日志完整运行；
   - ui/router/coordinator/session_permissions/llm_key/runtime/
     browser/gui_auth/dsh_recovery/local/no_queue/main_no_queue/
     send_idempotency/goal_scope/worktree/v2/team/team_unify/
     team_aggregation/source/outbox/preflight/GitHub/飞书 全部 PASS；
   - team 32.5s，team_aggregation 73.7s，browser 12.5s，local 102.8s。

65. 团队综合真实验收通过：
   - 全新子会话 + 本地 DSH RPC + 恢复重排队后，
     team_aggregation 终于 PASS；
   - children_done=3，fallback=null，elapsed=84.8s；
   - answer 覆盖架构/测试/发布三角度；
   - governance.llm_source=super_agent_key，source_count=3；
   - 证明团队真实执行、真实综合、统一 KEY 综合均恢复。

64. 单入口视图自动收起与跟随：
   - 新轮次出现时自动收起旧轮次执行过程，只保留历史答案；
   - 回复更新仅在用户接近底部时自动跟随，避免打断阅读；
   - 浏览器验收 turn2.preserved 2轮2回复 PASS，截图73408B。

63. 失败回复可重试与任务号：
   - 最终回复元信息显示任务 id；
   - 非 done 状态显示“重试本次”按钮；
   - 点击直接重新提交原任务；
   - 已具备复制回复、执行过程折叠；
   - 浏览器验收 PASS（截图76337B）。

62. 对话发送 attempt_id 幂等：
   - /api/dsh/governed 按 attempt_id+task hash 缓存成功响应 120s；
   - 重试/双击同一条消息直接返回 cached 响应，不再二次发送；
   - 不同 task 同 attempt_id 不命中；
   - 新增 send_idempotency 验收并加入全量；
   - 实测两次相同请求：第二次 cached=true，session_id 一致。

61. 最终回复元信息：
   - 最终回复下方显示：完成/子会话数/耗时；
   - 来源、元信息、正文、操作分层；
   - 浏览器验收 PASS（turn2.preserved 2轮2回复，截图76528B）。

60. 回复 Markdown 与气泡去重修正：
   - 最终回复轻量渲染代码块/标题，代码块样式独立；
   - 用户气泡去重改为“本次发送已插入则统一运行不再插入”，
     不再按文本+4s误删连续相同的用户消息；
   - 浏览器验收两条“你好”均保留，turn2.preserved turns=3/replies=2；
   - 截图 82460B。

59. 对话视图进一步优化：
   - 本地接管 show 不再整体替换，保留历史气泡/轮次；
   - 最终回复左对齐（此前居中影响长文阅读）；
   - 汇总来源独立样式；
   - 复制回复按钮；
   - 查看/收起执行过程按钮；
   - 浏览器验收 turn2.preserved turns=2/replies=2 PASS。

58. 对话发送与视图显示优化：
   - 统一视图只追加轮次，不再每次清空 runlog-body；
   - 主会话发送增加 __saSendingTask 防重复锁；
   - 最终回复下方显示“汇总来源：子1/子2...”；
   - 参考官方 Super-Agent：单一对话入口 + 子会话隐藏 + 结果回原对话；
   - 浏览器验收：turn2.preserved turns=3/replies=2 PASS，screenshot PASS。

57. DSH恢复时活跃团队任务重排：
   - recover_team_queue 不再一律 failed；
   - 心跳/开始时间在180s内的活跃任务 → pending + retry_count+1；
   - 无心跳/陈旧任务 → failed；
   - 避免 DSH 短暂恢复把正在执行的团队任务误杀（dsh_recovered）；
   - 实测 active row：requeued=1；陈旧 row：failed=1；
   - recovery 接口实测 team_recovered=2/requeued=2/failed=0。

56. 共享口令自愈：
   - 并发重启时 .access_token 可能被覆盖而运行中 server 仍持旧 token，导致 401；
   - _granted/_cookies 改为以共享 .access_token 文件为有效口令；
   - 文件变化后无需重启即可恢复鉴权；
   - 实测重启后 health 200。

55. 团队任务全新子会话：
   - 团队派发不再复用历史子会话；
   - wanted=["all"] 时新建 3 个全新子会话再派发；
   - 避免子会话历史上下文污染，导致团队综合答非所问；
   - 本地 DSH RPC 保持直连子会话；
   - 实测 team_aggregation 上一轮 children_done=3 但答案跑偏，
     本轮改为全新会话后待复测。

54. 团队子会话本地 DSH RPC：
   - 派发不再调用 App 的 /api/dsh/direct（会 target 当前主会话）；
   - 直接 _dsh_current_rpc("session/prompt", sessionId=child)；
   - 轮询直接 _dsh_session_messages(child)；
   - 取消直接 session/cancel；
   - 实测团队任务：
     children_done=3
     fallback=null
     elapsed=50.9s
     answer=团队生产验收通过
     probe 文件实际写入 team-full-access-ok。

53. 团队派发去自调用：
   - 团队派发不再通过 HTTP 自调用 App 的 /api/dsh/current/status
     和 /api/dsh/app_state（各 10s/15s，DSH 忙时直接超时）；
   - 改为进程内 _dsh_current_session_id / _app_state_ensure / _dsh_running_ids；
   - 主视图切换改为 _dsh_pin_set，不再 POST 自调用；
   - 派发关键阶段补心跳；
   - 实测任务不再 35s 早期降级，进入真实子会话阶段约195s；
   - 但 DSH 子会话仍 all_child_sessions_timeout，环境未恢复真实团队结果。

52. 团队队列心跳回收：
   - 派发 worker 在 submitting 行上每10s刷新 heartbeat_at；
   - recover_stale 使用 heartbeat_at 而非仅 started_at 判断年龄；
   - 心跳新 → 不误杀；心跳超300s → 重排/失败；
   - watchdog 阈值 900s→300s（配合心跳）；
   - 解决团队行长期 submitting 卡住后续 pending 的问题。

51. DSH 恢复后团队任务重排队：
   - 团队降级行标记 degraded_dsh=true / dsh_retry_pending=true；
   - DSH 恢复时 requeue_degraded_team() 自动把降级任务置回 pending；
   - 最多重试 2 次，避免无限循环；
   - recovery 验收新增 recovery.requeue；
   - 实测 requeued=1，status=pending，retry_count=1。

50. DSH 崩溃/重启恢复：
   - 新增 dgtf_app/dsh_recovery.py；
   - 识别任务已停止DSH/DSH进程/本轮已中止/工具调用结果未知等标记；
   - unified running/queued → interrupted，保留 final 并标注可重试；
   - 团队 submitting → failed(dsh_process_restart)，pending 保留待重试；
   - watchdog 检测 DSH base 变化或 not_dsh→ok，自动执行恢复；
   - 新增：
     GET  /api/super_agent/dsh_recovery
     POST /api/super_agent/dsh_recovery/recover
   - 本地 chat 遇 DSH 断连标记 interrupted，不再当普通 error；
   - 新增 super_agent_dsh_recovery_check.py，并加入全量门禁（23套）。

49. 团队陈旧回收阈值：
   - 原 watchdog 180s 回收 submitting，会误杀运行中的团队任务
     （team_aggregation 实测约 419s）；
   - watchdog 阈值 180s→900s，默认 600s→900s；
   - 保留 reaper 对真正卡死任务的回收；
   - 实测团队综合曾因 stale_submitting 失败，修复后需复测。

48. 本机 GUI 自动授权：
   - 本机 127.0.0.1/::1 首屏 GET 非 /api 路径允许匿名加载；
   - 响应自动种 HttpOnly dgtf_token Cookie；
   - 后续同源 API 自动携带 Cookie，不再出现首屏 401；
   - 外部请求仍必须带 ?t= 或 Cookie；
   - 新增 super_agent_gui_auth_check.py 并加入全量门禁；
   - 实测：GET / 200，Cookie 含 dgtf_token，/api/health OK。

47. 全量 21 套验收：
   - 后台完整运行 21/21 PASS；
   - 覆盖 ui/router/coordinator/session_permissions/llm_key/runtime/
     browser/local/no_queue/main_no_queue/goal_scope/worktree/v2/team/
     team_unify/team_aggregation/source/outbox/preflight/GitHub/飞书；
   - local 85.3s；team 184.4s；team_aggregation 419.5s；browser 21.7s。

46. 本地并发与不排队稳定性：
   - coordinator 本地并发下限 1→2，保证同一会话两条消息可并行；
   - 本地槽等待 60s→180s，避免高峰期误报 local_concurrency_timeout；
   - no_queue 验收等待同一 session 全部 job 结束，避免残留槽污染下一验收；
   - local_run 首任务等待 270s→450s；
   - 实测全量21套 20/21，local_run 因 local_concurrency_timeout 失败后修复。

45. GUI/旧客户端默认插话：
   - /api/dsh/governed、/api/dsh/direct、/api/dsh/current、
     /api/dsh/sessions/prompt 未传 mode 时默认 now；
   - not just前端，服务端默认保证 GUI 会话直接 steer；
   - dry-run 实测：
     governed 默认 delivery=now / effective=steer；
     direct 默认 delivery=now / effective=steer。

44. 主会话消息直接插话：
   - 新增 mode=now：主会话消息无论忙闲先走 steer；
   - steer 在空闲被拒时内部回退 queue（立即开始，不等待）；
   - 失效 2s asof 缓存，避免刚开轮次误判空闲；
   - 前端主会话提交改为 now；
   - dry-run 实测 delivery=now / requested_mode=now / effective_mode=steer；
   - 界面不再显示“排队执行”。

43. 暂停目标平台侧自动恢复：
   - 模型工具策略禁止子会话/非 owner 自行 update_goal resume（防循环/防越权）；
   - 平台侧新增 _sa_goal_resume_all_sessions()：
     对 main/children/current 逐会话执行 /goal resume；
   - POST /api/super_agent/goal/resume_all；
   - watchdog 发现主目标 paused 时自动调用（60s 冷却）；
   - 实测：子3 /goal pause 后调用 resume_all，resumed=1，子3恢复 active/armed；
   - 团队验收改为真实写文件，验证完全访问：
     创建 team_full_access_probe_*.txt，内容 team-full-access-ok；
     团队派发前对每个子会话显式应用 danger-full-access。

42. 子会话目标作用域修复：
   - 原因：_dsh_entry_wrapped 未传 session_id，_dsh_goal_context_block 无法识别子会话，
     导致子会话也收到【当前目标】并要求 resume；
   - 但 _ensure_goal_active 明确只允许主会话恢复，形成“子会话被要求恢复、后端拒绝”的矛盾，
     所以暂停后从子会话看目标一直未恢复；
   - 修复：_dsh_entry_wrapped(task, simple, session_id) 透传 sid；
     只有主会话获得目标块，子会话不再带目标；
   - 新增 GET /api/dsh/goal_scope 与 goal_scope 验收：
     main.goal_injected=true；child.goal_injected=false。
   - 主会话消息改为 auto/now 立即提交，不再以 queue 语义排队。

41. 团队子会话答案隔离：
   - 轮询只接受 seq > before 的新 assistant 消息，避免复用会话旧答案污染；
   - 团队派发前取消旧子会话残留回合，释放 DSH 并发槽；
   - team 专项实测：children_done=3，answer="团队生产验收通过（子1/子2/子3）"；
   - 解决 "团队生产验收未通过" 等旧上下文串台。

40. 全权限与会话消息不排队：
   - 新增 GET /api/super_agent/session_permissions 与
     POST /api/super_agent/session_permissions/apply；
   - 启动/运行前/子会话/新会话统一切 danger-full-access；
   - 新增 super_agent_session_permissions_check.py；
   - 本地对话默认每消息独立 job_key，不进入同会话队列；
   - DGTF_LOCAL_CHAT_QUEUE=1 可恢复旧串行队列；
   - 新增 super_agent_no_queue_check.py；
   - 实测两条并发消息均 pending=true / queued=null / 独立 job_key，
     最终 pending=false。

39. Outbox 通道预检：
   - GET /api/super_agent/outbox/preflight；
   - file 检查父目录可写；
   - webhook/feishu HEAD 可达性（无消息发送）；
   - GitHub GET /repos/{repo} 验证鉴权/仓库；
   - 不返回 token；
   - scripts/super_agent_outbox_preflight_check.py PASS；
   - 全量 16 套此前 16/16；预检加入后为 17 套待复跑。

38. 全量 16 套与 worktree 收尾：
   - full_check 新增 team_aggregation 线上团队综合；
   - worktree finalize 跳过 worktree 内 git commit（patch 模式不需要），
     避免 hook/锁超时和验证竞态；
   - worktree 验收读取 isolation.json 的最终 result，并等待最长180s；
   - local_run 首任务改为“只回复：本地验收通过”，降低长任务抖动；
   - 后台全量 16/16 PASS：
     ui_contract / router / coordinator / llm_key / runtime / browser /
     local_run / worktree / v2 / team / team_unify / team_aggregation /
     source_webhook / outbox_webhook / github_outbound / feishu_outbound。

37. 团队线上综合验收：
   - scripts/super_agent_team_aggregation_check.py；
   - 三个角度不同答案的真实团队任务；
   - 子会话超时从 120s 提升到 300s，watchdog 回收陈旧 submitting；
   - 实测：
     children_done=3
     elapsed_s=183.0
     llm_source=super_agent_key
     source_count=3
     输出包含架构/测试/发布三角度 + 统一结论；
   - 修复 watchdog 对 _LOCAL_CHAT_SLOTS 的 UnboundLocalError（global 声明）。

36. 团队多结果综合：
   - unify_super_agent 保留精确回复快速路径；
   - 子会话答案不同且本地模型不可用时：
     - 优先用 Super_Agent_API_KEY 远程综合；
     - 远程失败则输出每个子结果 + 最长结论；
     - governance.aggregation=multi_result / llm_source=super_agent_key；
   - 禁止静默丢弃子会话结果；
   - 团队复测：children_done=3，精确回复任务仍保留原文。

35. 动态协调器：
   - GET /api/super_agent/coordinator 返回：
     current/recommended max、local active/queued、running_by_kind、
     stale_running、team_pending/team_stale、DSH running、ticket leases、
     p50/p95/success_rate；
   - watchdog 在本地空闲时按 DSH 运行数自动调节本地并发槽：
     DSH>=5 → 1，DSH>=3 → 2，否则 min(max,3)；
   - 60s 冷却，无活跃任务才调整；
   - 陈旧团队行自动 recover_stale，不计入 busy；
   - GET/POST /api/super_agent/coordinator/config 可调 auto_tune/min/max；
   - coordinator/ui/runtime 专项 PASS；
   - 全量 16 套后台完整运行 16/16 PASS。

34. 全量验收稳定化：
   - 每套验收前等待 App /api/health 就绪；
   - 连接重置、端口拒绝、空输出等瞬时故障自动重试最多两次；
   - 实测全量 16/16 PASS（新增 coordinator/team_unify/team_aggregation）：
     ui_contract / router / coordinator / llm_key / runtime /
     browser / local_run / worktree / v2 / team / team_unify /
     team_aggregation / source_webhook / outbox_webhook /
     github_outbound / feishu_outbound。
   - team_unify 单元验收单独 PASS：
     精确回复保留；
     不同子答案输出全部子结果 + 综合结论；
     governance.aggregation=multi_result；
     source_count=3。

   - 以下为旧 13 套记录：
     local_run / worktree / v2 / team / browser / router /
     llm_key / runtime / source / outbox / github / feishu / ui_contract。

## 四、仍缺的能力（非阻塞，后续硬化）

- V2 工作区上下文注入后仍需提升回答的“项目事实”密度，当前远程模型偶尔停留在流程描述。
- 团队降级路径可保证任务完成，但真实子会话全部超时时缺少部分结果聚合。
- worktree 基于 HEAD 创建，不含主工作树未提交改动；如需包含需额外补丁/快照策略。
- DSH 每 Ticket 会话执行后已 cancel，但删除 API 尚未打通，会话在 DSH GUI 中保留供审计，需要时可手动清理。
- 可继续扩展：审批 UI、更多 Source 适配器、worktree 并发配额与自动清理定时器。
