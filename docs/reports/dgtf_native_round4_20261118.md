# DGTF 1:1 原生架构 · Round 4 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现。Round 4 完成真实 LLM 端到端验证（两个控制面），并接入 App 控制参数。

## 1. 真实 LLM 端到端

使用 App 已配置的 DeepSeek 凭据，真实调用 LLM，不使用 ReferenceExecutor：

### 1.1 LayerScheduler（生产状态机 + 父子帧）

任务：用本地小模型替代远程大模型做日常问答，分析优势/风险/决策。

- status=done，ok=true，steps=5
- 实际层：1 → both → 0 → 1 → all（状态驱动跳层；不是固定顺序）
- closure：decision/actions/not_do/residual_risks/provenance/confidence 全齐
- 耗时 31.7s；memory events 11（episodic 5 / procedural 5 / semantic 1）
- 证据：docs/reports/native_live_r4.json

### 1.2 Scheduler v2（MAPE-K / EVOI / MPC / Pareto）

同一任务，control=scheduler：

- status=done，ok=true，control_plane=scheduler_v2
- 决策轨迹：0:r1 → 1:r1 → both:r2 → all:r1
- quality=0.575，stop_reason=四层均已完成
- closure 六件套齐全；耗时 37.3s
- 证据：docs/reports/native_live_r4_scheduler.json

这两次运行证明：LLM 执行面、四层契约、状态机/调度器、EML 记账能在真实调用下闭环。

## 2. App 接线

- /api/super_agent/unified/run 增加 native_control 透传（layer_scheduler / scheduler）。
- 结合 engine=dgtf_native，App 可显式选择：
  - engine=dgtf_native + native_control=layer_scheduler（状态机/父子帧）
  - engine=dgtf_native + native_control=scheduler（Scheduler v2）
- dgtf_native 仍不是默认引擎；默认路径不变。

## 3. 验证

- native 单测 12/12 PASS
- native 门禁 11/11 PASS
- SA 全量单测 253/253 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- 真实 LLM：LayerScheduler 与 Scheduler v2 各 1 次 done

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 默认接管/UI | dgtf_native 显式可选；未接管非对话默认；架构卡未显示 native trace/frames |
| 生产 parity | 未与 kernel_engine 同任务做质量/轨迹/成本 A/B |
| prompt 质量 | 真实契约已通过，但答案质量仍需抽样评测 |
| EML 语义写回 | episodic/procedural 已写；semantic 修正/击败/巩固策略仍简化 |
| 原生默认安全 | 真实 LLM 一次跑 30–40s；接管默认前需预算/降级策略 |

目标未完成，goal 继续 active。下一轮：native vs kernel_engine 同任务 A/B + 默认接管评估。
