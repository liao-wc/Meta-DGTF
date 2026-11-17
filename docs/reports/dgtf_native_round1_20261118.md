# DGTF 1:1 原生架构 · Round 1 进展（2026-11-18）

目标：把 Super Agent 的架构从“11 层适配”推进到 **原版 DGTF 三平面 1:1 实现**。

本轮已落地 **原版控制面/执行面核心**，不是又一次重写。

## 1. 已接原版模块（非复制近似）

| 平面 | 原版模块 | 原生接线 |
|---|---|---|
| 控制面 | dgtf_v2_port.layer_state_machine.LayerScheduler | skip/jump/policy_jump/auto_request/auto_layer_reentry 全部可用 |
| 控制面 | dgtf_v2_port.jump_stack.JumpStack | 根帧/层帧/policy 帧压栈、执行完回父帧、snapshot 持久化 |
| 执行面 | dgtf_v2_port.contracts | LAYER_CONTRACTS + validate_result 硬闸；越权/缺项 ContractViolation |
| 知识面 | dgtf_v2_port.memory.MemoryLake | 每次层结果 record_outcome；只输出数值先验/统计 |
| 状态机快照 | LayerScheduler.snapshot() | layer_scheduler.trace/state/jump_stack/policy_path 全量回传 |

实现：
- dgtf_super_agent/src/dgtf_native/executor.py：LayerExecutor 协议 + ReferenceExecutor（确定性参考执行面）
- dgtf_super_agent/src/dgtf_native/runtime.py：DGTFNativeRuntime / run_native
- dgtf_arch/engine.py：新增 dgtf_native 适配器（显式 engine="dgtf_native"）
- dgtf_arch/contracts.py：ENGINE_NAMES 加入 dgtf_native

## 2. 已能证明的行为

- **状态驱动跳层**：无张力/无决策目标 → before_layer skip；有未决/张力 → jump_request / auto_reentry。
- **父子帧**：JumpStack 的 jump_layer → executed → return_layer、jump_policy → ... → root_done 在 trace 中真实出现。
- **契约闸**：坏 LayerResult（缺 outputs/越权/空闭合）直接 blocked，不发布。
- **预算**：calls/tokens/rounds 超限 blocked。
- **记忆隔离**：MemoryLake 只记 outcome/数值先验，不把答案写回调度。

门禁 scripts/test_dgtf_native.py 8/8 PASS；单测 7 项；fast_gate 37/37。

## 3. 与完整 1:1 的差距（后续轮次）

| 缺口 | 现状 | 下一步 |
|---|---|---|
| 真实 LLM 层执行器 | 只有 ReferenceExecutor，确定性参考 | 按四层契约接 LLM prompt/JSON；失败降级但留 flags |
| Scheduler v2（MAPE-K/EVOI/MPC/Pareto） | 原生 runtime 用 LayerScheduler（生产状态机）；参考 Scheduler 未接 | 作为控制面可选策略接入，保留可回放 trace |
| EML 完整检索/AGM/TMS/巩固 | MemoryLake 已实例化，只用了 outcome/prior | 接 BM25/RRF/MMR 检索、事件双时态、先验注入 |
| 默认路径/App/UI | dgtf_native 仅显式可选 | 验证质量后接管非对话默认；架构卡显示 layer/frames |
| 与生产引擎 parity | kernel_engine 仍独立 | 对同一任务做 native vs production 轨迹/质量对照 |
| 纯对话 | 仍 backend_chain 逐字 | 保持早前硬约束；不强行套四层 |

## 4. 验证

- python scripts/test_dgtf_native.py → PASS 8 checks
- python -m unittest dgtf_super_agent.tests.test_dgtf_native → 7/7
- python fast_gate.py → 37/37
- 纯对话 golden 仍 32/32 逐字
- 全 SA 套件 248 项（OCR 单测为已有环境 flaky，单跑 PASS）

## 5. 边界

- ReferenceExecutor 是参考执行面，**不冒充 LLM 答案**；它证明的是原版状态机/父子帧/契约闸。
- native 目前不是 App 默认；真实内容质量未验证前不接管。
- 目标未完成，goal 继续保持 active。
