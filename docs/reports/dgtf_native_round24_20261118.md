# DGTF 1:1 原生架构 · Round 24 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. App dry 本地路径实测优化

- /api/super_agent/unified/run 对 dry_run 强制同步返回：
  - dry_run 是健康检查/压测路径，不再起后台线程 + 前端轮询；
  - 其他 async 任务行为不变。
- 实测：
  - App dry p95 348.37ms → **267.2ms**（目标 ≤300ms，已达成）
  - chat p95 34.1ms
  - plan p95 0.020ms
  - cold import 128ms
  - perf_sa_gate **PASS 6/6**
- App 自测 495/0，file_integrity 已刷新。
- 证据：docs/perf_sa_latest.json

## 2. 真实场景与 parity（沿用 Round 23 证据）

- 真实运行样本 8/8（证据搜索、takeover、歧义 native-aware、auto、默认 auto、Scheduler v2、LayerScheduler、预期审计阻断）
- 离线场景矩阵 13/13
- 生产 parity 可重放 39/39 state=100%；全量 40 包 97.5% 仅 1 包视图空不可重放
- 证据：docs/reports/real_scenario_matrix_r23.json、native_production_parity.json

## 3. 验证

- native 单测 21/21 PASS
- native 门禁 17/17 PASS
- SA 全量单测 273/273 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0 PASS
- perf_sa_gate 6/6 PASS

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| native 性能 | 中位 30.15s，目标 ≤28s |
| native 费用 | ¥0.037，目标 ≤¥0.033 |
| 真实 13 类 | 8 个真实样本，未覆盖全部 13 类 |
| 人工/双盲质量 | 模型评审位置偏差 |
| App HTTP 全链路 | 服务端进程可能仍旧代码，HTTP 全链路样本未刷新 |

目标未完成，goal 继续 active。下一轮：native 时延/费用优化 + 真实场景补齐。
