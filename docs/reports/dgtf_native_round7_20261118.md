# DGTF 1:1 原生架构 · Round 7 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现。Round 7 做生产答案 A/B 采样与 native_policy 灰度/回滚设计。

## 1. 生产答案 A/B 采样

选择历史生产包（run_20261116_084102_18088_43df5ea0，问 2026年11月人工智能+行动重点应用场景）：

- 生产 answer_summary：957 字，answer_ready=false（生产侧也未判定可交付）。
- 原生真实 LLM：826 字，status=done，steps=5，23.0s，closure 六件套完整，frames root_done。
- 词面 Jaccard=0.333；原生答案明确写“证据不足，只能列为不可判定”，没有编造。
- 证据：docs/reports/native_answer_ab_r7.json

结论：本轮是“答案长度/闭合/耗时/重叠”采样，不是质量评分；不能据此宣称原生答案与生产等价。
生产侧 answer_ready=false，原生也如实标记证据不足，这一点是诚实一致的。

## 2. native_policy 灰度/回滚设计

三种值（默认 off）：

- off：完全保持现网路径。
- shadow：记录 native_shadow（would_engine=dgtf_native、would_route、actual_engine、active=false），不执行、不改变答案。
- takeover：只读/研究任务走 dgtf_native；写任务、带图、显式 engine/prefer、dry_run 不劫持。
- 回滚：DGTF_SA_NATIVE_POLICY=off 或 ctx.native_policy=off；显式 engine/prefer 永远优先。
- App /api/super_agent/unified/run 已透传 native_policy。

## 3. 组合答案

- 新增 dgtf_native/compose.py：从 layer1 answer_set + both synthesis + all decision 组合用户答案；
- LayerScheduler 与 Scheduler v2 共用，不再只返回一句 closure decision；
- 不生成新事实，只拼接已有层产物。

## 4. 验证

- native 单测 13/13 PASS
- native 门禁 13/13 PASS
- SA 全量单测 257/257 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（Round 6 复验）

## 5. 仍差

| 缺口 | 现状 |
|---|---|
| 生产答案质量 parity | 只 1 个 A/B 采样，未做多样本/人工评分 |
| 默认接管 | native_policy 默认 off；未真正接管 |
| 生产 side 未就绪 | 生产样例 answer_ready=false；需选可交付样本 |
| jump_count/1 份 state 差异 | 仍未逐包解释 |
| 默认安全 | takeover 缺预算/回滚/熔断策略 |

目标未完成，goal 继续 active。下一轮：多样性 A/B 样本 + 默认接管预算/回滚/熔断设计。
