# DGTF 1:1 原生架构 · Round 32 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. 自适应 NativeGate

- NativeGate 从固定 Semaphore 升级为 Condition + 动态 limit：
  - max/min：默认 3 / 1；
  - EWMA 延迟、error_rate；
  - ok 且延迟低于 low_ms → limit+1；
  - 失败或 EWMA 高于 high_ms → limit-1；
  - metrics 增加 limit / ewma_ms / error_rate / waited / rejected。
- 默认阈值 high_ms=45000、low_ms=25000：正常单任务 25–35s 不误降并发；只有 >45s 或失败才收缩。
- 单测 3/3：并发上限、超时拒绝、失败收缩/成功恢复。

## 2. 自适应压测观察

强制 high_ms=30000/low_ms=18000 跑 5 路并发：

- gate limit 收缩到 1；
- 5/5 done/published/quality 100；
- wall **99.4s**（比固定 3 路 36.6s 慢很多）→ 证明阈值过激会牺牲吞吐。
- 因此生产默认回到 high=45s/low=25s，保留 3 路吞吐，只在长尾/失败时收缩。
- 证据：docs/reports/app_http_concurrency5_adaptive_r32.json

## 3. 验证

- gate 单测 3/3 PASS
- native 单测 25/25 PASS
- native 门禁 17/17 PASS
- SA 全量单测 278/278 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0 PASS

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 审计质量反馈 | gate 只看延迟/engine ok，未把 audit fail 反馈给限流 |
| 真实类别覆盖 | 13 个真实证据，类别仍不齐 |
| native 单任务时延 | 24.7–28.6s，目标 ≤28s |
| 人工/双盲质量 | 模型评审位置偏差 |

目标未完成，goal 继续 active。
