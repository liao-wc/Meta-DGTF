# DGTF 1:1 原生架构 · Round 17 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优。

## 1. native-aware review（解决误杀）

Round 16 发现：native 诚实回答“证据不足/无法确认”会被 full_power LLM review 判 negative，导致 audit fail。

Round 17 修复：

- 新增 review.native_contract_review：
  - 仅对 dgtf_native 且 quality>=70、closure 六件套完整、frames root_done 生效；
  - 以四层契约/closure/quality 作为复核信号；
  - 空答案、过程性文本、quality 不足、closure 缺失仍判 negative；
  - review 记录 full_power=true、native_aware=true、quality，可审计。
- pipeline 分支：
  - native 高质量 → native-aware 契约复核；
  - 非 native 或低质量 → 原 full_power LLM review/repair，不改变旧路径。
- engine.meta.native 增加 closure，供复核判据。

## 2. 关键证据

- 歧义任务（DGTF 三平面是什么）：
  - Round 16：native 诚实不确定 → full_power review negative → audit fail/published false；
  - Round 17：native-aware review → ok=true、audit=pass、published=true、answer 1559 字、quality 100、24.4s。
  - 证据：docs/reports/app_native_takeover_native_review_r17.json
- 递归任务成功样本仍为 854 字/quality 100/audit pass/published/25.1s（Round 16 证据）。
- 新增 full_power 单测：test_native_takeover_runs_through_arch 断言 native_aware。

## 3. 验证

- native 单测 21/21 PASS
- native 门禁 17/17 PASS
- SA 全量单测 270/270 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 默认接管 | native_policy 默认 off；shadow/auto 未落地 |
| 生产 parity | state 97.5%，jump_count 元数据 |
| 人工/双盲质量 | 模型评审位置偏差 |
| 性能后续 | 队列并发/App 本地路径未做 |
| 真实场景矩阵 | 未建立 |

目标未完成，goal 继续 active。下一轮：native_policy=shadow/auto 分阶段接管 + 真实场景矩阵。
