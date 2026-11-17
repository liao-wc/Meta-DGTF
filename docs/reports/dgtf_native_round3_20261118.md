# DGTF 1:1 原生架构 · Round 3 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现。Round 1 控制面/帧栈/契约；Round 2 真实 LLM 层执行器；Round 3 接 Scheduler v2 与 EML 检索。

## 1. Round 3 新增

### 1.1 Scheduler v2 控制面

- dgtf_native/scheduler.py 新增 SchedulerExecutor：
  - 把 LayerExecutor 适配到原版 Scheduler 的 (Action, WorldState) 协议；
  - 原版 Scheduler 的 MAPE-K / EVOI / MPC / Pareto / 安全盾全部生效；
  - control=scheduler 时 native 使用 Scheduler v2；默认仍用生产同款 LayerScheduler。
- 运行时输出 control_plane=scheduler_v2、schedule_trace（decisions/score/evoi/cost/stop_reason/quality）。
- 原版预算/依赖/契约仍由 Scheduler 的 legal/budget 检查执行。

### 1.2 EML 知识面接入

- run 开始时 MemoryLake.retrieve(question, k=8)，作为 memory_recall 注入每层 prompt（只作参考，不是答案）。
- 每层结果写 episodic 事件（layer_result），运行结束 consolidate。
- scheduler_priors 仍只返回数值，contains_content=False。
- native 输出 memory_recall / memory stats，便于审计“调度受影响但没有内容泄漏”。

## 2. 已验证

- native 单测 12/12：参考/LLM/重试/无 key/坏契约/预算/跳层/父子帧/engine、Scheduler v2、EML recall/priors。
- native 门禁 11/11 PASS（新增 Scheduler v2 + EML）。
- SA 全量单测 253/253 PASS（skipped=1）。
- fast_gate 37/37。
- 纯对话 golden 32/32 逐字不变。

## 3. 仍然缺口

| 缺口 | 现状 |
|---|---|
| 默认接管/App/UI | dgtf_native 仍显式可选；未接管非对话默认；架构卡未展示 frames/scheduler trace |
| 质量对照 | native（LayerScheduler/Scheduler v2）vs kernel_engine 同任务轨迹/质量/成本未 A/B |
| 层 prompt 质量 | 契约已硬校验，但真实任务 prompt/JSON 质量需评测 |
| 记忆写回策略 | episodic 已写；semantic 修正/击败/巩固策略需按原版语义细化 |
| 生产 parity | 未证明 native 与 Meta-DGTF-V2.4.1 输出/轨迹等价 |

目标未完成，goal 继续 active。下一轮：native vs production A/B + 默认接管评估，或先补默认/UI 观测。
