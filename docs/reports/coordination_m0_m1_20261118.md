# Coordination Plane · M0/M1 实施报告（2026-11-18）

目标：把 Super Agent 从“规则选一个引擎”升级为任务画像 → 能力匹配 → 计划 → 协调执行的通用自主智能体。

## 已实现

### 1. TaskProfiler
- 新包 dgtf_arch/coordination/profile.py
- 输出 meta_dgtf.super_agent.task_profile.v1：
  intent / side_effect / complexity / evidence_need / uncertainty /
  output_type / requires_tools / write_intent / vision / explicit_engine /
  pure_chat / signals
- 纯对话、显式 engine、dry_run 走确定性快路径；无网络、无 LLM 分类。

### 2. CapabilityRegistry
- coordination/capabilities.py
- 引擎能力表：
  backend_chain：fast_chat/synthesis/answer/vision
  agent_loop：read_tools/write_tools/execute/code/research
  dgtf_native：reasoning/research/evidence/closure
  kernel_engine：deep_verify/research/production
- 硬约束 + 质量/成本/健康打分；native breaker/gate 降权；
- 写/执行只允许 agent_loop；纯对话只允许 backend_chain；视觉只允许 backend。
- select_engine 支持显式 engine 最高优先。

### 3. Planner（DAG-ready）
- coordination/planner.py
- 单节点：简单任务保持原 oracle 路径；
- 多节点：写/执行且需要证据时，生成 n1 只读研究 + n2 执行，n2 依赖 n1；
- 计划 schema meta_dgtf.super_agent.orchestration.v1：
  nodes/edges/selected/profile/max_parallel/max_nodes/shadow
- 挂到 exec_plan.orchestration 与 exec_plan.task_profile。

### 4. Coordinator
- coordination/coordinator.py
- 拓扑执行、依赖检查、并行上限、节点失败跳过依赖、最终合并；
- engine_runner 把节点转换为 run_engine 调用；read_tools 节点强制 read-only；
- 节点失败/跳过/耗时进入 engine_result.meta.orchestration。

### 5. Pipeline / API
- pipeline L5：
  - orchestration=shadow（默认）：只记录计划，不改变执行；
  - orchestration=auto 且多节点：走 coordinator；
  - 单节点仍走原 run_engine，兼容。
- arch 新增 task_profile / orchestration（plan/nodes/failed/skipped/events）；
- App /unified/run 透传 orchestration / orchestration_max_nodes /
  orchestration_max_parallel / native_tools。

## 验证

- 新增 coordination 单测 6/6：
  - profile 表驱动
  - engine 排序/显式优先
  - 单节点/多节点计划
  - 并行+依赖、失败跳过
  - pipeline shadow 记录计划且答案不变
- SA 全量单测 286/286 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0 PASS

## 未完成（下一阶段）

- native 只读 ToolBroker 尚未接入；
- App 架构卡尚未展示节点图；
- 多节点 auto 尚未真实 canary；
- 能力反馈（EML 数值先验）尚未回写；
- 复杂任务分解仍只有“研究→执行”一种模式。

默认 orchestration=shadow，因此当前不改变线上执行；下一步从只读研究/多交付场景 canary 开始。
