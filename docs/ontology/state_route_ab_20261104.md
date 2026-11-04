# 状态选层离线审计（2026-11-04）

> 用最近产物反推状态，比较 selector 路线与真实 route。
> **这是事后审计，不是在线质量 A/B；不能证明“省层不降质”。**

## 当前结果

- 最近 20 份产物：跳过层合计 **10**；
- 风险行（跳过 both 但有张力 / 跳过 all 但有决策）**0**；
- 证据：docs/state_route_ab_latest.json；
- 工具：scripts/state_route_ab.py。

## 说明

- 状态由产物反推（answer_ready/reason/question_type/threads），存在事后偏差；
- 跳过 10 层只说明“按当前规则会少跑”，不代表质量不变；
- 切默认 route 前必须做同题在线 A/B（质量/ready/成本/张力保留）。
