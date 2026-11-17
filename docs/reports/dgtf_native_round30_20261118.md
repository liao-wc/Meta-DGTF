# DGTF 1:1 原生架构 · Round 30 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. Native 并发闸（backpressure）

新增 dgtf_native/gate.py：

- NativeGate：BoundedSemaphore(max_concurrent) + timeout + metrics；
- 默认 DGTF_NATIVE_MAX_CONCURRENT=3，DGTF_NATIVE_GATE_TIMEOUT=120s；
- run_engine 仅在 engine=dgtf_native 时 acquire/release：
  - 等待超时 → stop_reason=native_gate_timeout，可回退后端；
  - 每次结果写 meta.native_gate（active/peak/total/acquired/waited/rejected）。
- 单元测试：
  - 2 槽 5 线程峰值 ≤2、全部完成、active 归零；
  - 超时拒绝计数正确。

## 2. 3 路并发 App 实测（带闸）

三题同时提交（递归 / HTTP 状态码 / 哈希表）：

| 指标 | 结果 |
|---|---|
| wall | **39.6s** |
| 完成/发布 | 3/3 done、3/3 published |
| engine | 3/3 dgtf_native，fallback 0 |
| quality | 3/3 100 |
| gate peak | 3 |
| gate waited/rejected | 0 / 0 |
| 单任务答案 | 992 / 1643 / 1889 字 |

- 相比上一轮 3 路 41.0s 略有改善；
- 峰值 3 说明并发受控；4 路及以上会排队或超时回退（待压测）。
- 证据：docs/reports/app_http_concurrency_r30.json

## 3. 验证

- native 单测 23/23 PASS
- gate 单测 2/2 PASS
- native 门禁 17/17 PASS
- SA 全量单测 277/277 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0 PASS

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 真实 13 类 | 12 个真实样本 |
| 并发压测 | 只测 3 路；4+ 排队/超时策略未压测 |
| native 单任务时延 | 24.7–28.6s，目标 ≤28s |
| 人工/双盲质量 | 模型评审位置偏差 |

目标未完成，goal 继续 active。
