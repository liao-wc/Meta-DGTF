# DGTF 1:1 原生架构 · Round 21 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优，并做真实场景迭代。

## 1. 生产 parity 可重放口径

- 40 个生产包中 39 个可重放（视图完整），1 个视图为空不可重放，明确列出。
- 可重放口径：
  - executed 层序列 100%
  - policy_path 100%
  - current_policy 100%
  - state **39/39 = 100%**
  - jump_count 仍为执行驱动元数据，不纳入状态等价
- 全量 40 包 state 97.5% 仅因那 1 个不可重放包；不再掩盖。
- 证据：docs/reports/native_production_parity.json

## 2. 离线场景矩阵扩到 13/13

scripts/scenario_matrix.py 新增并全部 PASS：

1. pure_chat
2. write_not_native
3. shadow_no_exec
4. auto_native
5. ambiguous_publish
6. budget_blocked
7. cache_hit
8. breaker_fallback
9. explicit_engine_priority
10. wall_budget
11. cost_budget
12. no_key_blocked
13. scheduler_v2

全程无 API；覆盖正常/边界/失败/回滚。证据：docs/reports/scenario_matrix_r21.json

## 3. 验证

- native 单测 21/21 PASS
- native 门禁 17/17 PASS
- SA 全量单测 272/272 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 真实 13 类场景 | 目前只有离线矩阵；真实 API 样本不足 |
| 人工/双盲质量 | 模型评审位置偏差 |
| 队列并发/App 本地路径 | 未做 |
| 性能重采样 | 默认 auto 后 P50/P95/费用未重测 |
| App 全链路 | 仅少量 native 样本 |

目标未完成，goal 继续 active。下一轮：真实场景样本（auto/证据/写保护）+ 队列并发/性能重采样。
