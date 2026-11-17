# App V2.14.0（2026-11-17）· M2 大爆炸删除旧链 + M3 四层/真实审计接管 · SA V0.13.0

## 一句话

旧输入执行链（v2_mainchain / route_kernel / team / closed_loop / orchestration / 旧 kernel-service 等 36 个 SA 模块）已从代码库删除；统一入口、旧 V2/全链/闭环/引擎端点全部改由 11 层架构与新收编模块承载，纯对话 golden 保持不变。

## 删除范围

- 36 个 SA 旧链模块：`v2_mainchain`、`v2_chain_*`、`route_kernel`、`route_memory`、`team`、`team_state`、`synthesis`、`composer`、`service`、`kernel`、`scheduler`、`state`、`contracts`、`executors`、`layer_pools`、`closed_loop`、`orchestration`、`autonomy`、`autonomy_loop`、`autonomy_templates`、`dgtf_engine_bridge`、`dgtf_jobs`、`dgtf_job_runner`、`dgtf_tools`、`team_jobs`、`runtime`、旧 `server/cli/client/__main__`、`approvals`、`sandbox`、`guards`、`memory` 等
- 旧测试/仿真：`test_executors`、`test_kernel`、`test_team`、`test_v2_mainchain`、`test_route_kernel`、`test_server`、`test_sandbox_service`、`test_orchestration`、`dgtf_super_agent/sim`
- App：`_super_agent_unified_run_impl` 旧链分支、`mode=v2/team/local` 旧分支、`agent_console` 旧 v2main 主链实现

## 替代

| 旧能力 | 新实现 |
|---|---|
| 统一入口 | 永远走 `dgtf_arch.run`；`dispatch=false` 仅兼容别名 |
| 四层/团队 | `dgtf_arch.four_layer` + `team_engine` |
| 检索/复核/缓存 | `retrieval` / `review` / `cache` |
| 运行历史/统计/健康/导出 | `runstore`（兼容旧 `runs/v2main`） |
| App 控制意图 | `preflight.app_action` |
| DGTF 引擎状态/任务 | 移植内核 `kernel.status` + App `engine_runner` |
| 团队队列/多子会话 unify | `team_engine` |
| 本地团队 dry/v2 | `four_layer` + 11 层 runner |

## M3：四层引擎与真实审计接管

- `retrieval` 接入 agent_loop/research/execute 路径，证据进 `arch.retrieval`；纯对话不注入。
- `review` 接入 L6 后：空答案/过程文本/占位/agent_loop 未完成 → negative → `pre.review` fail。
- `audit.runtime` 对 agent_loop 强制 lane 存在与 route 覆盖；fail 阻断发布。
- oracle 对工具/写任务（remote 可用、非只读）优先 `agent_loop`；纯对话仍直答。
- 验证：M3 接管门 8 checks PASS；纯对话 golden 32/32；SA 238/238；fast_gate 36/36；E2E `sa-6a9daaf02b`。

## M4：App 与 Super Agent 性能

- App 架构事件落盘节流（仅关键点必写），减少每次 run 的完整 JSON 写盘。
- Runstore 增加 1.5s 读缓存，状态/历史轮询不再反复扫描全部 run 目录。
- 新增 `scripts/perf_sa_gate.py`（6 项，相对 M0 基线），接入 final_acceptance；M4 6/6 PASS。
- 纯对话不触发检索/四层/内核审计，无额外付费调用。

## 兼容

- 旧端点保留 URL：`/api/agent/v2main/*`、`/api/agent/fullchain/*`、`/api/agent/closed_loop/*`、`/api/agent/dgtf/*`、`/api/llm/cache_*`、`/api/agent/dsh/takeover`
- `agent_console` 保留 `v2main_run/history/stats/health/cost/export/detail` 函数名，内部改走 11 层/runstore
- 旧 run 产物仍可读；新 run 产物 schema 不变
- `pre-old-chain-delete` tag 保留，可整提交回滚

## 验证

| 项 | 结果 |
|---|---|
| 纯对话 golden | **32 / 32 PASS（逐字）** |
| SA 单测 | **233 / 233 PASS（skipped=1）** |
| fast_gate | **35 / 35 PASS** |
| App 自测 | **495 / 0 PASS** |
| 架构 E2E | **PASS**：run `sa-6a9daaf02b` |
| 兼容端点 smoke | status/v2main history/dgtf status/closed_loop state/orchestration plan/cache stats 200 |

## 边界

- 删除的是“输入执行链”，mission/task_queue/proposals/guard/自学习/EML 控制面保留。
- `kernel_engine` 仍显式 opt-in，分钟级/可能计费；默认日常路径仍是 `backend_chain` / `agent_loop`。
- 回滚用 `git revert` 或 tag `pre-old-chain-delete`，不保留双轨运行开关。
