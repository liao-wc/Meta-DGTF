# DGTF 1:1 原生架构 · Round 35 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. NativeGate FIFO 公平队列

- Condition 增加 ticket 队列：先到先服务；
- metrics 增加 queue_depth（next_ticket - serving）；
- 避免等待者随机抢占，适合并发舰队排队。
- 单测 4/4 保持通过。

## 2. 5 路并发 + 真实 audit fail 触发反馈

| 指标 | 结果 |
|---|---|
| wall | **75.6s** |
| 完成/发布 | 4/5 published；1 个 SQL 任务 audit fail |
| engine | 5/5 dgtf_native，fallback 0 |
| gate | peak 3，队列 depth 1–2，waited 2，rejected 0 |
| audit_fail_n | **1（真实触发）** |
| limit | 部分快照已从 3 收到 2 |

- SQL 任务 quality 90、audit fail（质量/证据问题，非引擎异常）。
- 证明 audit 反馈链路在真实失败上生效；同时暴露 5 路并发下质量波动。
- 证据：docs/reports/app_http_concurrency5_fifo_r35.json

## 3. 真实场景矩阵 15/15（含 1 个预期负样本）

- 真实样本：**15/15 符合预期**
  - 14 个正向 + 1 个已知 audit fail 触发样本
- 离线场景：**13/13 PASS**
- 证据：docs/reports/real_scenario_matrix_r35.json

## 4. 验证

- gate 单测 4/4 PASS
- native 单测 25/25 PASS
- native 门禁 17/17 PASS
- SA 全量单测 280/280 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0 PASS

## 5. 仍差

| 缺口 | 现状 |
|---|---|
| 并发质量波动 | 5 路并发出现 1 个 audit fail（SQL） |
| native 单任务时延 | 24.7–28.6s，目标 ≤28s |
| 人工/双盲质量 | 模型评审位置偏差 |
| 1:1 生产质量 | 真实失败样本存在，仍需质量调优 |

目标未完成，goal 继续 active。
