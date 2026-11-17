# DGTF 1:1 原生架构 · Round 28 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. App HTTP 默认 full_power 样本（native 成功）

请求：默认 auto、默认 full_power、read-only 深度研究。

| 项 | 结果 |
|---|---|
| engine | **dgtf_native** |
| fallback | 空 |
| answer | 731 字 |
| quality | 100 / A |
| review | full_power=true、**native_aware=true**、pass |
| audit / published | pass / true |
| frames | root_done |
| 耗时 | 27.8s |
| 费用 | ¥0.0362 |

证据：docs/reports/app_native_http_fullpower_r28.json

这补上了 Round 27 的缺口：App HTTP 默认 full_power 路径已真正走 native 并发布。

## 2. 真实场景矩阵扩到 10/10

新增两个真实 App HTTP 样本后：

- 真实样本：**10/10 符合预期**
- 离线场景：**13/13 PASS**
- 覆盖：外部证据、takeover、歧义 native-aware、auto、默认 auto、Scheduler v2、App HTTP（full_power=false/true）、LayerScheduler、预期审计阻断。

证据：docs/reports/real_scenario_matrix_r28.json

## 3. 验证

- native 单测 23/23 PASS
- native 门禁 17/17 PASS
- SA 全量单测 275/275 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（Round 27）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 真实 13 类 | 10 个真实样本，仍差 3 类 |
| native 时延 | 中位 28.6s，目标 ≤28s |
| 人工/双盲质量 | 模型评审位置偏差 |
| App 全链路性能 | HTTP 27.8s，未做 p50/p95 多点采样 |

目标未完成，goal 继续 active。
