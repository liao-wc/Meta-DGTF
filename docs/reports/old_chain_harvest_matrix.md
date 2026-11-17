# 旧链收编矩阵与删除清单（M0/M1 前置）

- 日期：2026-11-17
- M0 基线：App 2.13.0 / SA V0.12.0 / 引擎 V2.4.1；M2 完成：App 2.14.0 / SA V0.13.0
- 目标：先把旧链里真正可复用的经验搬进 11 层，再在 M2 单提交删除旧执行链。
- 原则：只删“输入执行链”，保留 mission/task_queue/proposals/guard/自学习/EML 等控制面；纯对话 golden 是硬门。

## 一、收编矩阵

| 旧模块 | 可复用经验 | 新归宿 | M2 处置 |
|---|---|---|---|
| `backend_dispatch.py` / `backend_impls.py` | 舰队 quality/cost 排序、显式后端、降级、timeline、留痕 | L5 fleet（保留） | 保留；加可用性快照缓存 |
| `route_kernel.py` | 层内检索、答案/运行缓存、provider 选择、对话直答、并发锁 | `retrieval.py` / `cache.py` / `output.py` | 删除 |
| `route_memory.py` | 会话记忆通道（content/context/self） | `four_layer.py` memory | 删除 |
| `layer_pools.py` | 四层候选池（candidates/sub_questions/evidence/actions） | `four_layer.py` pools | 删除 |
| `v2_mainchain.py` | lane 重试、review/repair、negative markers、repair delta、closure | `review.py` + L6/L7 | 删除 |
| `v2_chain_runner.py` / `v2_chain_tools.py` / `v2_chain_cli.py` | workspace/LLM 执行器、结构复核、CLI | `engine.py` 适配器；新 CLI 走 `dgtf_arch` | 删除 |
| `team.py` | StatefulChainTeam、Hierarchical/AgentTeam、PhaseDelegatingExecutor | 只保留四层子集到 `four_layer.py` | 删除其余类 |
| `team_state.py` | TeamStateMachine、RouteFrame、父子帧/jump stack | `four_layer.py` state | 删除 |
| `synthesis.py` / `composer.py` | 答案合成、报告/markdown | `output.py` / `publication.py` | 删除 |
| `service.py` / `kernel.py` / `scheduler.py` / `state.py` / `contracts.py` / `executors.py` | AgentKernel、四阶段 plan、AgentState、StepResult/ToolSpec | `four_layer.py` / `engine.py` 的类型子集 | 删除 |
| `closed_loop.py` | DSH 团队队列、多子会话 unify、turn error、四闭环证据 | `team_engine.py` / `output.unify` / `acceptance` | 删除 |
| `orchestration.py` | 并行子会话策略（max_children/timeout/retry） | `team_engine.py` | 删除 |
| `autonomy.py` / `autonomy_loop.py` / `autonomy_templates.py` | 有限停止原因、预算/无进展/环境不可用、动作模板 | `four_layer.py` stop/budget | 删除 |
| `dgtf_engine_bridge.py` / `dgtf_jobs.py` / `dgtf_job_runner.py` / `dgtf_tools.py` | 旧引擎触发/任务/工具 | `kernel_engine` + `runstore` | 删除 |
| `team_jobs.py` | 旧团队作业 | `team_engine.py` | 删除 |
| `runtime.py` / `server.py` / `cli.py` / `client.py` / `__main__.py` | 旧 standalone Agent runtime/HTTP/CLI | 新入口 `dgtf_arch` + App | 删除 |
| `approvals.py` / `sandbox.py` / `guards.py` / `memory.py` | 旧 server 的审批/沙箱/守护/记忆 | App 自身审批/新 four_layer memory | 删除 |
| `agent_console.v2main_run/_v2main_*` | 确定性直答、workspace evidence、LLM target、质量阈值、历史/成本 | `preflight.py` / `retrieval.py` / `runstore.py` | 删内部实现，保留函数名兼容壳 |
| App 本地 chat worker | DSH 会话绑定、goal clear、超时、隔离、并发槽 | 保留为本地交互适配器，执行走统一 pipeline | 保留 |
| `autonomous.py` / `executor_port.py` | LLM 工具循环、权限/审批、写门禁、动作沙箱、RemoteExecutor | 保留并重构到 `four_layer`/`engine` | 保留 |
| `autonomy_driver.py` | mission 执行器/本地模型探测 | 保留（控制面） | 保留 |
| `mission.py` / `task_queue.py` / `proposals.py` / `guard.py` / `self_learning.py` / `critique.py` / `skill_library.py` / `sa_eml.py` / `eml_bridge.py` | 控制面/学习面 | 原样保留，只更新 import | 保留 |
| `status.py` | 状态面板 | 重写为 `runstore` + `kernel.status` | 重写，不删 |

## 二、删除清单（M2 单提交）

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

删除/重写测试：`test_executors.py`、`test_kernel.py`、`test_team.py`、`test_v2_mainchain.py`、`test_route_kernel.py`、`test_server.py`、`test_sandbox_service.py`、`test_autonomy_systems.py` 的旧链部分。

## 三、App 兼容壳

- `/api/super_agent/unified/run` 永远走 `dgtf_arch.run`；`dispatch=false` 仅标记 deprecated。
- 删除 `_super_agent_unified_run_impl`、`_super_agent_v2_worker`、`mode=v2/team/local` 分支。
- 旧端点保留 URL，内部换新：
  - `/api/agent/v2main/*` → `runstore` / `dgtf_arch.run`
  - `/api/agent/fullchain/*` → `runstore` / architecture model
  - `/api/agent/closed_loop/*` → `team_engine`
  - `/api/agent/dgtf/*` → `kernel.status` / App engine_runner
  - `/api/agent/dsh/takeover` → `dgtf_arch.run(engine=agent_loop)`
  - `/api/llm/cache_*` → `dgtf_arch.cache`
  - `/api/agent/route` → `dgtf_arch.preflight`
- `agent_console` 只保留 `v2main_run/history/stats/health/cost/export` 兼容壳。
- UI 旧面板改标题/数据源，不 404；删除旧配置项。

## 四、M0 基线证据

- 纯对话 golden：`dgtf_super_agent/tests/fixtures/chat_golden.json`（32 条）
- parity 门：`scripts/test_sa_chat_parity.py`
- 性能基线：`docs/reports/sa_baseline_perf.json`
- 当前基线读数（2026-11-17）：pipeline chat p50 37.4ms / p95 45.6ms；plan 0.016ms；run.json 24.6KB；6 个产物文件；App dry-run p50 237.8ms / p95 274.6ms；冷导入 dgtf_arch 159ms。

## 五、M1 已落地模块（2026-11-17）

| 模块 | 内容 | 测试 |
|---|---|---|
| `dgtf_arch/four_layer.py` | 四层类型/plan/路线帧/checkpoint/resume/预算停止/输出收束；`autonomous.run_autonomous` 已切到它 | `test_dgtf_arch_four_layer`（6） |
| `dgtf_arch/review.py` | negative/positive、review/repair、repair delta、异常留痕 | `test_dgtf_arch_review`（5） |
| `dgtf_arch/cache.py` | 答案缓存 key/TTL/淘汰/统计 | `test_dgtf_arch_cache`（4） |
| `dgtf_arch/retrieval.py` | 层内检索/workspace evidence/grounding 谓词 | `test_dgtf_arch_retrieval`（4） |
| `dgtf_arch/preflight.py` | app_action 确定性预判 + executor classify | `test_dgtf_arch_preflight`（3） |
| `dgtf_arch/runstore.py` | 新 run + 旧 v2main 兼容的 list/detail/stats/health/export | `test_dgtf_arch_runstore`（2） |
| `dgtf_arch/team_engine.py` | DSH 队列/优先级/stale 恢复/多子会话 unify/并行 plan | `test_dgtf_arch_team_engine`（4） |

M1 不删旧模块、不把新模块放进默认路径；旧链仍存在，纯对话 golden 不变。

## 六、M2 删除结果（2026-11-17）

- 已删除 36 个旧输入执行链模块（清单见第二节），8 个旧测试与 `dgtf_super_agent/sim`。
- App 删除 `_super_agent_unified_run_impl` 旧链分支、`mode=v2/team/local` 分支、`agent_console` 旧 v2main 主链实现。
- 统一入口永远走 `dgtf_arch.run`；旧 V2/全链/闭环/引擎/缓存端点保留 URL，内部换新。
- 验证：纯对话 golden 32/32 逐字 PASS；SA 单测 238/238；fast_gate 36/36；App 自测 495/0；E2E `sa-f738f99c16` PASS。
- 回滚点：tag `pre-old-chain-delete`。

## 七、非目标

- 不删除 mission/task_queue/proposals/guard/自学习/EML 控制面。
- 不删除 App 本地 chat 交互外壳；只替换执行链。
- 不在 M2 改视觉设计；只改数据源与标题。
- 不以结构指标替换纯对话答案；golden 逐字比对是硬门。
