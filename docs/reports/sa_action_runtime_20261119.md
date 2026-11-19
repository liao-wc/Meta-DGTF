# SA 统一行动运行时（LLM + 工具 + 行动 + 规则兜底）

日期：2026-11-19

## 目标
- 不再把「App 控制」写成单一固定句式。
- 规则、LLM、行动、fallback 统一编排。
- standalone / linked 两种执行形态。
- 每个行动可追溯（trace_id + 候选 + 选择 + 耗时）。
- 动态路径选择，规则优先保证稳定，LLM 负责灵活。

## 模块
dgtf_super_agent/src/dgtf_arch/action_runtime.py

输入：
- task
- mode: auto / rule / llm / single / linked
- execute_commands

候选：
1. rule candidate
   - preflight.app_action
   - app_control 命令解析
   - 复合词（并/然后/同时）规则补动作
2. llm candidate
   - app_tools.plan_with_llm
   - tool calling: open_sheet / refresh_all / goal_control / run_command

选择：
- mode=rule：优先规则
- mode=llm：优先 LLM
- mode=auto：规则精确命中直接走；模糊/复合请求 LLM
- mode=linked：复合动作全部执行
- LLM 失败/非法工具 → 规则兜底
- 规则也没有 → fallback=chat，交回普通 SA 对话

执行：
- App 动作：返回给前端，由 _saControlExecuteAction 执行
- run_command：executor_port 白名单；默认 dry-run，execute_commands 才执行
- 每个动作记录 frontend/executed/dry_run

## 可追溯
每次 run 生成：
dgtf_memory/action_traces/<trace_id>.json

包含：
- trace_id / task / mode_requested / mode_selected
- candidates: source/kind/score/action_count/reason
- selected / compound / reason
- steps: 每个动作 ok/executed/frontend/detail
- elapsed_ms / started / finished / ok

API：
POST /api/sa/action/run
GET  /api/sa/action/trace?trace_id=...

## 动态最优
ActionStats：
dgtf_memory/sa_feedback/action_stats.json
- 按 source|kind 记录 n/ok/latency
- 参与候选打分
- 规则和 LLM 路径都可持续学习成功率/延迟

## 架构位置
- 在 L1-L5 之前作为控制面入口
- 11 层骨架不变
- 只把 App/工具/直接行动从纯聊天路径中抽出，交给统一运行时
- 复杂任务 fallback 仍回 backend_dispatch / DAG / native

## 实测
规则：
打开SA面板 → source=rule, mode=standalone, actions=1

LLM：
帮我把工作区切到SA面板那边 → source=llm, mode=standalone, actions=1

联动：
打开SA面板并刷新 → source=rule, mode=linked, actions=2

每个都有 trace 文件，GET trace 可读。

## 边界
- LLM 单轮工具选择，不是无限 tool loop。
- App 动作只返回给前端执行；后端不直接改 DOM。
- run_command 仍限白名单；任意 shell 走 /api/sa/exec DSec-lite。
- 规则兜底覆盖当前固定控制；未知操作 fallback 普通 SA。
## 前端执行修复
- app_actions 批量动作传入 _saControlExecuteAction 时必须给每个动作唯一 id。
- 原实现传 {kind,action} 无 id：_saControlActionDone 初值为空字符串，
  比较 "" === "" 直接 return，导致「已执行 App 控制」文字出现但面板没打开。
- 修复：传入 `run.id#index` 作为动作 id。
- 真实浏览器验证：scripts/ui_sa_control_check.py PASS。
## 本轮继续完善 1-5

### 1. 有限多轮 tool loop
- app_tools.plan_with_llm 支持 max_rounds（默认1，联动/复合最多2）。
- 每轮把 tool_calls 与 tool 结果回给模型，最多 4 个动作。
- ActionRuntime trace.candidates 记录 rounds。

### 2. 前端/后端执行边界
- App 动作：frontend=true，由 _saControlExecuteAction 执行。
- 命令动作：后端执行，记录 executed / command_mode / detail。
- app_actions 每个动作有唯一 id，避免去重误判。

### 3. 统一命令策略
- 新增 command_policy.py：whitelist / sandbox 同入口。
- ActionRuntime 支持 command_mode=auto|whitelist|sandbox。
- /api/sa/action/run 可传 command_mode。
- 白名单命令走 executor_port；其它走 DSec-lite 沙箱。

### 4. 普通 SA run 纳入 action trace
- 新增 trace_arch(root, arch)。
- pipeline._finish 为每个 backend/DAG/native run 写 action_traces/arch-<run_id>.json。
- arch 增加 action_trace_id；ActionStats 记录 arch|mode。
- /api/sa/action/trace 可查普通 run 的 trace。

### 5. 统一 envelope / 动态最优
- ActionRuntime 作为控制面入口；普通 run 通过 trace_arch 进入同一追踪体系。
- ActionStats 记录 rule/llm/arch 的成功率/延迟。
- 后续可把 backend/DAG/native 候选也纳入同一评分器。
## 再继续：回执与后端候选统计
- 新增 ActionRuntime.ack：前端执行后回执，trace 记录 acks，ActionStats 记录 frontend|ack。
- POST /api/sa/action/ack。
- trace_arch 额外写 backend|name 统计（engine backend 兜底）。
- preferred_backend 从 ActionStats 的 backend|name 行选择成功率高/延迟低的后端。
- unified/run 在未显式 prefer_backend 时使用该动态首选。
- command_policy 执行结果写入 command|mode 统计。
- 实测：
  - app_actions → ack → trace.acks
  - command whitelist dry-run：command|whitelist n=2 ok=2
## 最终补充（2.15.24）
- 工具轮数 1-4 可配置（配置项 sa_max_tool_rounds）。
- Super Agent 配置新增：
  - sa_execute_commands
  - sa_command_mode
  - sa_max_tool_rounds
- 前端执行动作后 POST /api/sa/action/ack；trace.acks 持久化。
- command_policy 写入 command|whitelist / command|sandbox 统计。
- trace_arch 写 backend|name；preferred_backend 动态选择。
- /api/sa/action/run 支持 command_mode / max_tool_rounds / execute_commands。
- 验证：SA 411/411、App 自测 516/0、acceptance 40/9/0、UI 控制 PASS。