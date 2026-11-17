# DGTF 1:1 原生架构 · Round 16 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优。

## 1. native 接管小流量（SA 全链路，非裸 runtime）

script scripts/native_takeover_traffic.py 走 dgtf_arch.run：
- ctx.native_policy=takeover，permission=read-only，deep 任务；
- 经 oracle → native engine → 11 层审计/发布。

### 成功样本

任务：用三句话解释递归并给边界条件。

- engine=dgtf_native，backend=dgtf_native
- answer 854 字，quality 100/A，frames root_done
- audit=pass，published=true，25.1s
- 证据：docs/reports/app_native_takeover_r16.json

### 重要负面样本（集成风险）

任务：DGTF 三平面架构分别是什么？

- native 诚实回答“给定材料无法确认 DGTF 具体三平面定义”，quality 100（结构/契约/诚实分高）
- full_power review 连续判 negative（“未回答实质内容”）
- repair 后仍 negative，audit=fail，published=false，停止 audit_blocked
- 证据：docs/reports/app_native_takeover_audit_fail_r16.json

结论：native + App full_power review 存在语义冲突——review 把“诚实不确定”判为不合格。
在 default takeover 前必须做 native-aware review 策略，否则会误杀诚实答案。

## 2. 新增验证

- full_power 单测新增 test_native_takeover_runs_through_arch（ReferenceExecutor，无 API）
- scripts/native_takeover_traffic.py 支持 --run/--task/--out 复现小流量
- 本轮不改变默认 native_policy（仍 off）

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
| native-aware review | full_power review 会误杀诚实不确定的 native 答案 |
| 人工/双盲质量 | 模型评审位置偏差，不能替代人工 |
| 默认接管 | native_policy 默认 off |
| 生产样例口径 | answer_ready/closure 不统一 |
| jump_count/1 份 state | 未逐包解释 |
| 性能后续 | 队列并发/App 本地路径未做 |

目标未完成，goal 继续 active。下一轮：native-aware review + 默认接管预算/回滚小流量。
