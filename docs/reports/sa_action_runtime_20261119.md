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