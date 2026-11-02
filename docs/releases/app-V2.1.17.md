# App V2.1.17 发布说明（2026-11-02）

> 类型：PATCH（墙钟预算模式改走 hybrid）。引擎 V2.2.124 不变。

## 1. 墙钟预算模式（效率档）

- 用户显式给 `wall_budget_s`/`max_seconds`、非 quality_first、本地健康时：
  深链路从“并行 B”改为 **hybrid 串行**；
- 热岛题实测：B 墙钟预算路径 cap 0.1017/345s/339.4k；
  hybrid 深链路 cap 0.3876/355s/300.7k ⇒ 同墙钟下质量更高、tokens 更少；
- 默认（无墙钟预算）仍为 cloud serial（质量优先）；quality_first 路径不变。

## 2. 实现与验证

- build_plan：cloud+deep_plan+wall_budget+本地健康 ⇒ backend=hybrid/serial、scm/djm=local；
- 实跑 plan 验证：带 wall_budget_s=300 ⇒ backend=hybrid/parallel=serial；默认 ⇒ cloud/serial；
- App selftest 475/0；fast_gate / 一键验收见最新证据。
