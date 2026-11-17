# M2 大爆炸删除旧链报告（2026-11-17）

- App：2.14.0
- Super Agent：V0.13.0
- 引擎：V2.4.1（未改）
- 回滚点：tag `pre-old-chain-delete`（commit `413f5f88` 之后）

## 1. 删除

### 1.1 SA 模块（36）

```text
v2_mainchain.py          v2_chain_cli.py       v2_chain_runner.py
v2_chain_tools.py        route_kernel.py       route_memory.py
team.py                  team_state.py         synthesis.py
composer.py              service.py            kernel.py
scheduler.py             state.py              contracts.py
executors.py             layer_pools.py        closed_loop.py
orchestration.py         autonomy.py           autonomy_loop.py
autonomy_templates.py    dgtf_engine_bridge.py dgtf_jobs.py
dgtf_job_runner.py       dgtf_tools.py         team_jobs.py
runtime.py               server.py             cli.py
client.py                __main__.py           approvals.py
sandbox.py               guards.py             memory.py
```

### 1.2 测试/仿真/旧脚本

- `test_executors.py`、`test_kernel.py`、`test_team.py`、`test_v2_mainchain.py`、`test_route_kernel.py`、`test_server.py`、`test_sandbox_service.py`、`test_orchestration.py`
- `dgtf_super_agent/sim/`
- `dgtf_super_agent/scripts/standalone_no_b_audit.py`
- `scripts/closed_loop_check.py`、`scripts/closed_loop_dsh_queue_worker.py`
- 旧文档：`dgtf_super_agent/docs/sim_harness.md`、`super_agent_v2_mainchain.md`、`super_agent_v2_standalone_acceptance.md`

### 1.3 App

- 删除 `_super_agent_unified_run_impl` 旧链分支（app_action/local/team/v2）。
- 统一入口 `/api/super_agent/unified/run` 永远走 11 层；`dispatch=false` 仅兼容别名。
- `agent_console` 删除旧 v2main 主链实现（workspace evidence/LLM target/retry/quality/cost 旧逻辑）。
- 旧 V2/全链/闭环/引擎/缓存端点保留 URL，内部换新。

## 2. 替代实现

| 旧能力 | 新实现 |
|---|---|
| 统一入口 | `dgtf_arch.run` |
| 四层/团队 | `dgtf_arch.four_layer` + `team_engine` |
| 检索/复核/缓存 | `retrieval` / `review` / `cache` |
| 运行历史/统计/健康/导出 | `runstore`（兼容旧 `runs/v2main`） |
| App 控制意图 | `preflight.app_action` |
| DGTF 状态/任务 | `kernel.status` + App `engine_runner` |
| 本地团队 dry/v2 | `four_layer` + 11 层 runner |
| 任务 worker | 新 `autonomous_runner.py`（11 层） |

## 3. 验证

| 项 | 结果 |
|---|---|
| 纯对话 golden | **32 / 32 PASS（逐字）** |
| SA 单测 | **233 / 233 PASS（skipped=1）** |
| fast_gate | **35 / 35 PASS** |
| App 自测 | **495 / 0 PASS** |
| 架构 E2E | **PASS**：run `sa-62884284fe` |
| 兼容端点 smoke | `/api/agent/status`、`/api/agent/v2main/health|history`、`/api/agent/dgtf/status`、`/api/agent/closed_loop/state`、`/api/agent/orchestration/plan`、`/api/llm/cache_stats` 均 200 |
| 删除扫描 | App/SA 源码不再 import 被删模块 |

## 4. 边界

- 只删输入执行链；mission/task_queue/proposals/guard/自学习/EML 控制面保留。
- 旧 run 产物可读；新 run 产物 schema 不变。
- `kernel_engine` 仍显式 opt-in；默认路径 `backend_chain` / `agent_loop`。
- 不保留双轨运行开关；回滚用 tag/revert。
