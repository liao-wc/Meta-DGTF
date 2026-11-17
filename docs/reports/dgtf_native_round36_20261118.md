# DGTF 1:1 原生架构 · Round 36 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. 并发质量调优：max_concurrent 3 → 2

5 路并发对比：

| 配置 | wall | 发布 | quality | 失败 |
|---|---|---|---|---|
| max=3 | 75.6s | 4/5 | 4×100 + 1×90 | 1 个 SQL audit fail |
| max=2 | **95.5s** | **5/5** | **5×100** | 0 |
| max=2 gate | peak 2，queue_depth 3，waited 3，rejected 0 | | | |

结论：max=3 吞吐更高但 5 路下出现真实 audit fail；max=2 牺牲约 20s 换来 100% 发布与质量。
**默认改为 max=2**（DGTF_NATIVE_MAX_CONCURRENT=2），需要峰值吞吐可显式设 3。
- 证据：docs/reports/app_http_concurrency5_max2_r36.json
- 对照失败：docs/reports/app_http_concurrency5_fifo_r35.json

## 2. FIFO/自适应/audit 反馈保留

- FIFO ticket + queue_depth；
- limit 可随 EWMA/错误/audit fail 在 [1,2] 内收缩（max=2）；
- 5 路 max=2 实测 0 audit_fail。

## 3. 真实场景矩阵 15/15

- 真实样本：15/15 符合预期（14 正向 + 1 预期 audit fail）
- 离线：13/13
- 证据：docs/reports/real_scenario_matrix_r35.json（样本路径已更新到 r36 max2 证据）

## 4. 验证

- gate 单测 4/4 PASS
- native 单测 25/25 PASS
- native 门禁 17/17 PASS
- SA 全量单测 280/280 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（Round 35）

## 5. 仍差

| 缺口 | 现状 |
|---|---|
| 吞吐 vs 质量 | max=2 可靠但 wall 95.5s；max=3 更快但有失败 |
| native 单任务时延 | 24.7–28.6s，目标 ≤28s |
| 人工/双盲质量 | 模型评审位置偏差 |
| 1:1 最终收口 | 仍需生产质量/真实类别证据 |

目标未完成，goal 继续 active。
