# DGTF 1:1 原生架构 · Round 22 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. 默认 auto 真实样本

任务：请做深度研究：用三句话解释递归并给出边界条件。

- engine=dgtf_native（默认 native_policy=auto，未显式指定）
- answer 878 字，quality 100/A，frames root_done
- audit=pass，published=true，**22.0s**
- 证据：docs/reports/app_native_default_auto_r22.json

## 2. 队列原子领取（超级舰队并发基础）

TaskQueue 增加：
- 跨进程文件锁（O_CREAT|O_EXCL）保护 claim/recover_stale；
- claim(worker_id, lease_seconds) 写入 worker_id/lease_until；
- recover_stale 支持 lease 过期回收，保留旧 started 超时兼容。
- 新增测试 test_queue_claim_atomic：5 线程并发领取 5 任务，0 重复。

基准：25 个任务 / 8 workers：
- claimed=25，unique=25，duplicate=0
- 309.69ms，约 80.7 claims/s
- 证据：docs/reports/queue_claim_r22.json

## 3. 性能/parity 重采样

- 生产 parity 可重放口径：39/39 state=100%；全量 40 包 state 97.5% 仅因 1 包视图空。
- 场景矩阵 13/13 PASS（离线，无 API）。
- native 基线（6 次真实运行）：
  - 中位耗时 30.15s
  - 中位答案 983 字
  - 中位费用 ¥0.037
- App 本地基线未变：chat p95 34.05ms、dry p95 348.37ms、cold import 145.34ms。
- 证据：docs/reports/perf_baseline_r22.json

## 4. 验证

- native 单测 21/21 PASS
- native 门禁 17/17 PASS
- SA 全量单测 273/273 PASS（skipped=1，新增原子领取）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 5. 仍差

| 缺口 | 现状 |
|---|---|
| 真实 API 13 类 | 目前默认 auto 仅少量样本，写保护/证据/歧义真实样本不足 |
| 人工/双盲质量 | 模型评审位置偏差 |
| App 本地路径 | dry p95 348ms 未优化 |
| 性能目标 | native 中位 30.15s，目标 ≤28s；费用 0.037，目标 ≤0.033 |
| App 全链路 | HTTP 样本未刷新（服务端进程可能仍是旧代码） |

目标未完成，goal 继续 active。下一轮：真实 API 场景扩样 + App 本地路径优化 + 性能目标推进。
