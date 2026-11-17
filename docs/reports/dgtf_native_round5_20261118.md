# DGTF 1:1 原生架构 · Round 5 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现。Round 5 补“参考实现 parity + 原生架构可观测”。

## 1. 与原版参考实现 parity

新增原生 vs 原版 Orchestrator（MockLayerExecutor）的确定性对照：

- 同一任务分别跑：
  - native LayerScheduler + ReferenceExecutor
  - 原版 dgtf_v2_port.orchestrator.Orchestrator
- 判据：两侧 closure 都必须有 decision/actions/not_do/residual_risks/provenance；native 必须 root_done。
- 门禁 scripts/test_dgtf_native.py 扩到 13 checks，含 orchestrator-parity。
- 这不是“生产引擎输出 parity”，而是原生运行时与原版参考实现的契约/闭合 parity。

## 2. 原生架构可观测

- pipeline._finish 在 arch 顶格写入 arch.native（来自 engine.meta.native）：
  - control_plane（layer_scheduler / scheduler_v2）
  - layer_scheduler.trace/state/policy_path
  - frames（根帧/子帧/root_done）
  - budget / memory / schedule_trace。
- view.run_brief 增加 native 摘要；App 架构卡新增一行：
  - DGTF native：控制面 · 帧栈 root_done/深度 · 调度质量 · 状态。
- /api/super_agent/unified/status 返回的 latest.arch 已可直接看到 native 信息。

## 3. 验证

- native 单测 13/13 PASS（新增原版 Orchestrator parity）
- native 门禁 13/13 PASS
- SA 全量单测 254/254 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测重启后复验（本轮 UI 一行 + arch 输出）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 生产 parity | 未与 kernel_engine / Meta-DGTF-V2.4.1 同任务 A/B；本轮只做参考实现 parity |
| 默认接管 | dgtf_native 仍显式可选；未接管非对话默认 |
| 层 prompt 质量 | 真实契约已过，答案质量未抽样评分 |
| EML 语义写回 | episodic/procedural 已写；semantic 修正/击败/巩固仍简化 |
| 默认安全 | 真实 LLM 一次 30–40s；需要预算/降级策略 |

目标未完成，goal 继续 active。下一轮：生产引擎 parity 采样 + 默认接管评估（只读/研究先试）。
