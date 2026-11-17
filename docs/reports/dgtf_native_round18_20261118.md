# DGTF 1:1 原生架构 · Round 18 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. native_policy=auto 分阶段路由

新增 auto 模式（off | shadow | auto | takeover）：

- shadow（当前默认）：只记录 native_shadow（would_engine/would_route/actual_engine/active=false），不改变执行；
- auto：只读/研究任务在 native 可用、无写意图、无图片、预算允许、熔断关闭时走 dgtf_native；
- takeover：显式强制同条件；
- off：一键回滚。
- 显式 engine/prefer 永远优先；写任务/带图/dry_run 不被劫持。
- env：DGTF_SA_NATIVE_POLICY=shadow（默认）/auto/takeover/off；App 透传 native_policy。

## 2. auto canary 真实运行

任务：用三句话解释递归并给边界条件。

- engine=dgtf_native，backend=dgtf_native
- decision why：native_policy=auto：只读/研究任务走 DGTF native
- answer 622 字，quality 100/A，frames root_done
- audit=pass，published=true，25.7s
- 证据：docs/reports/app_native_auto_r18.json

对比 takeover 样本（25.1s/854 字）与上一轮歧义 native-aware review（24.4s/1559 字），auto 路径行为一致。

## 3. 验证

- native 单测 21/21 PASS
- native 门禁 17/17 PASS
- SA 全量单测 272/272 PASS（skipped=1，新增 auto/shadow 路由测试）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 默认 auto | 当前默认 shadow；canary 已过，是否切 auto 需按样本扩大 |
| 生产 parity | state 97.5%（1 包不可重放），jump_count 元数据 |
| 人工/双盲质量 | 模型评审位置偏差 |
| 性能后续 | 队列并发/App 本地路径未做 |
| 场景矩阵 | 仅少量小流量，未形成 12 类矩阵 |

目标未完成，goal 继续 active。下一轮：扩大 auto canary、建 12 类场景矩阵、生产 parity 可重放口径、队列并发。
