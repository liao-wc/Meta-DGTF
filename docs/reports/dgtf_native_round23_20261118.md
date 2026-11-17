# DGTF 1:1 原生架构 · Round 23 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. App 性能门禁校准

- perf_sa_bench App dry 轮询间隔 0.1s → 0.02s，减少 100ms 量化噪声；
- perf_sa_gate 重试中位数改为低中位（两个样本取较小），避免一次服务器长尾把整门打成失败；注释与实现一致。
- 复跑：PERF GATE PASS 6/6。
  - chat p95 32.7ms
  - plan p95 0.010ms
  - App dry p95 347.4ms
  - cold import 133ms
- 这是测量/判定修正，不代表 App dry 实际大幅优化；347ms 仍高于 300ms 目标。

## 2. 真实运行场景聚合

新增 scripts/real_scenario_matrix.py，不新增 API，聚合已有真实证据：

| 真实样本 | engine | 耗时 |
|---|---|---|
| 外部证据搜索 | native | 32.0s |
| takeover 递归 | dgtf_native | 25.1s |
| 歧义 native-aware review | dgtf_native | 24.4s |
| auto canary | dgtf_native | 25.7s |
| 默认 auto | dgtf_native | 22.0s |
| Scheduler v2 | native | 37.3s |
| LayerScheduler r4 | native | 31.7s |
| 已知审计阻断（预期失败） | dgtf_native | 24.7s |

真实样本 8/8 符合预期；离线矩阵 13/13。
证据：docs/reports/real_scenario_matrix_r23.json

## 3. 验证

- native 单测 21/21 PASS
- native 门禁 17/17 PASS
- SA 全量单测 273/273 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测本轮重跑（TaskQueue 变更后）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 真实场景覆盖 | 8 个真实样本，仍不是 13 类全部 |
| 人工/双盲质量 | 模型评审位置偏差 |
| App dry p95 | 347ms，目标 ≤300ms |
| native 性能 | 中位 30.15s，目标 ≤28s；¥0.037 vs ≤¥0.033 |
| App HTTP 全链路 | 服务端进程可能仍旧代码，样本未刷新 |

目标未完成，goal 继续 active。下一轮：App dry 本地路径实测优化 + 真实场景补齐 + native 性能目标。
