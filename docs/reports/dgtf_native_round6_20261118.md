# DGTF 1:1 原生架构 · Round 6 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现。Round 6 做了生产包 parity 采样与 native 默认接管评估开关。

## 1. 生产包 parity 采样

从 outputs/*.packed.json 取最近 40 份带 layer_scheduler.trace + views 的真实生产包，
用原生 LayerScheduler 重放 executed 层，并对比生产快照：

| 字段 | 一致率 |
|---|---|
| executed 层序列 | 100% |
| policy_path | 100% |
| current_policy | 100% |
| state（unknown/candidates/answers/threads/actions 等） | 97.5% |
| jump_count | 85% |

- 34/40 全字段一致；核心 core parity PASS（executed/policy/current=100%，state≥95%）。
- jump_count 是执行驱动元数据（生产引擎有额外 jump 调用），不作为状态等价判据，单独报告。
- 1 份 state 差异：生产 answers1=13，重放 0；该包视图缺少候选时生产侧另有注入，已标记。
- 证据：docs/reports/native_production_parity.json

结论：原生状态机对真实生产快照的 executed/policy/current 是 40/40 一致；state 97.5%；
不是“生产引擎输出/质量完全等价”，这点不能夸大。

## 2. native 默认接管评估开关

新增 native_policy 选项（默认 off，不改现网）：

- native_policy=takeover：
  - 深/研究任务（含 _DEEP_WORDS）走 dgtf_native；
  - 只读工具/研究（want_tools 且 permission=read-only）走 dgtf_native；
  - 写任务、带图任务、显式 engine/prefer、dry_run 不被劫持；
  - 纯对话仍 backend_chain。
- App /api/super_agent/unified/run 增加 native_policy 透传。
- native_policy=takeover 是“评估/灰度”开关，默认仍不启用；需先满足预算/降级策略。

## 3. 验证

- native 单测 13/13 PASS
- native 门禁 13/13 PASS
- 生产包 parity：40 包 core PASS
- SA 全量单测 256/256 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测重启后复验（本轮 App 仅加 native_policy 透传）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 生产输出/质量 parity | 只做了轨迹/state 采样，未做同任务答案质量 A/B |
| 默认接管 | native_policy 默认 off；未真正接管非对话默认 |
| prompt 质量 | 真实契约过，答案质量未抽样评分 |
| jump_count/1 份 state 差异 | 生产侧额外驱动/注入，尚未逐包解释完 |
| 默认安全 | 真实 LLM 30–40s；需要预算/降级/回滚策略 |

目标未完成，goal 继续 active。下一轮：生产输出 A/B 采样 + native_policy 灰度/回滚设计。
