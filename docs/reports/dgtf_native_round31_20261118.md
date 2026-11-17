# DGTF 1:1 原生架构 · Round 31 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. 5 路并发 App native 压测（NativeGate 生效）

5 个深度任务同时提交（递归 / HTTP 状态码 / 哈希表 / 二分查找 / SQL vs NoSQL）：

| 指标 | 结果 |
|---|---|
| wall | **36.6s** |
| 完成/发布 | 5/5 done、5/5 published |
| engine | 5/5 dgtf_native，fallback 0 |
| quality | 5/5 **100** |
| gate peak | **3** |
| gate waited | 2 |
| gate rejected | 0 |
| 单任务答案 | 992 / 1643 / 1889 / 1806 / 1785 字 |

- 串行估算约 5×25s=125s；并发墙钟 36.6s，约 **3.4x** 吞吐。
- gate 峰值 3，2 个任务排队后完成，0 拒绝：backpressure 生效。
- 证据：docs/reports/app_http_concurrency5_r31.json

## 2. 真实场景矩阵 13/13

新增 5 路并发样本后：

- 真实样本：**13/13 符合预期**
- 离线场景：**13/13 PASS**
- 证据：docs/reports/real_scenario_matrix_r31.json

## 3. 验证

- native 单测 25/25 PASS
- native 门禁 17/17 PASS
- SA 全量单测 277/277 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（Round 30）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 真实类别覆盖 | 13 个真实证据，但部分类别仍由离线覆盖，未做到 13 个不同真实类别 |
| 动态限流 | gate 固定 3；未根据延迟/错误率动态调整 |
| native 单任务时延 | 24.7–28.6s，目标 ≤28s |
| 人工/双盲质量 | 模型评审位置偏差 |

目标未完成，goal 继续 active。
