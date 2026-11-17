# DGTF 1:1 原生架构 · Round 2 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现。Round 1 接入了原版控制面/帧栈/契约；Round 2 把执行面从参考实现推进到真实 LLM。

## 1. Round 2 新增

- dgtf_native/executor.py 新增 LLMLayerExecutor：
  - 每层按 LAYER_CONTRACTS 生成专用 prompt；
  - LLM 必须返回 JSON；逐层 normalize + validate_result 硬校验；
  - 契约失败自动带错误重试 1 次；仍失败则 LayerExecutionError，runtime blocked；
  - decidable 无 citations、all 缺 actions/not_do/residual_risks/provenance 等直接拒绝，不补空话。
- DGTFNativeEngine 默认 native_executor 从 ReferenceExecutor 改为 LLMLayerExecutor；无 key 时失败并由 engine 层降级 backend_chain（fallback_from=dgtf_native）。
- 运行时保留 history（每次层执行结果），重试 flags 可审计。
- 门禁 scripts/test_dgtf_native.py 扩到 9 checks（加入 LLM 契约跑通）。

## 2. 已验证

- native 单测 10/10：参考执行面、LLM 契约、重试、无 key 阻断、坏契约阻断、预算、状态跳层、父子帧、engine adapter。
- native 门禁 9/9 PASS。
- SA 全量单测 251/251 PASS（skipped=1）。
- fast_gate 37/37 PASS。
- 纯对话 golden 32/32 逐字不变。

## 3. 仍然缺口

| 缺口 | 现状 |
|---|---|
| Scheduler v2（MAPE-K/EVOI/MPC/Pareto） | 原生 runtime 仍用生产同款 LayerScheduler；参考 Scheduler 未接 |
| EML 全量 | MemoryLake 只用了 outcome/prior；BM25/RRF/MMR、双时态、AGM/TMS 未接 |
| 默认接管/App/UI | dgtf_native 仅显式可选；未与 kernel_engine 做质量/轨迹对照 |
| 层 prompt 质量 | 已按契约生成，但仍需真实任务 A/B 与质量校准 |

目标未完成，goal 继续 active。下一轮：Scheduler v2 可选控制面 + EML 检索/先验注入 + native vs production 对照。
