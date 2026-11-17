# DGTF 1:1 原生架构 · Round 37 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. 双目标调度实验：max3 + initial2 爬坡

设想：初始并发 2，队列积压且质量健康时升到 3，兼顾吞吐与质量。

实测 5 路并发：

| 指标 | 结果 |
|---|---|
| wall | **110.7s** |
| engine | 4/5 native，1 个 fallback backend_chain |
| 发布 | 4/5 |
| quality | 4×100，1×90 audit fail |
| gate | peak 2，limit 一度收缩到 1，error_rate 0.2–0.25 |

结论：**爬坡策略失败**——延迟上升、出现 fallback 和 audit fail，比固定 max2 更差。
已回退默认 max=2；爬坡代码保留为可选（显式 DGTF_NATIVE_MAX_CONCURRENT=3），不作为默认。
- 证据：docs/reports/app_http_concurrency5_ramp_r37.json

## 2. 当前稳定配置

- 默认 max_concurrent=2（Round 36 证据：5/5 published、quality100、95.5s）
- FIFO ticket + queue_depth
- 自适应 limit [1,2]（EWMA/error/audit fail）
- audit 失败反馈保留

## 3. 真实场景矩阵 15/15

- 真实样本：15/15 符合预期（14 正向 + 1 预期 audit fail）
- 离线：13/13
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
| 吞吐 vs 质量 | 固定 max2 可靠但 95.5s；max3 更快但失败 |
| native 单任务时延 | 24.7–28.6s，目标 ≤28s |
| 人工/双盲质量 | 模型评审位置偏差 |
| 1:1 最终收口 | 仍需生产质量/真实类别证据 |

目标未完成，goal 继续 active。
