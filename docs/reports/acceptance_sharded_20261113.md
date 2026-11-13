# 分片验收运行记录（2026-11-13）

## 背景

并发会话争用导致全量 14 套件整跑难以一次完成（单飞锁被其他会话长时间持有、App 反复重启）。
采用分片验收：逐套件执行、结果落盘、可断点续跑、锁忙让位。

## 命令

    python scripts/run_super_agent_acceptance_sharded.py --budget-min 40
    # 续跑：python scripts/run_super_agent_acceptance_sharded.py --resume runs/super_agent_acceptance_shards/<ts>

## 本轮分片目录

    runs/super_agent_acceptance_shards/20261113_233649/

## 结果（截至记录时）

| 套件 | 结果 | 说明 |
|---|---|---|
| local_sa_e2e | PASS | — |
| v2_chain | PASS | — |
| v2_auto_route | PASS | — |
| v2_chain/v2_auto_route | PASS | 路由与主链正常 |
| batch_stress | FAIL | 执行时使用旧 90s HTTP 超时；已改 240s，待复跑 |
| unified_route | FAIL(rc=2) | App 瞬断；直接复跑 PASS |
| timeline_aggregation | FAIL | App 重启（连接重置） |
| local_priority | FAIL | App 重启导致队列清空 |
| unified_control | 运行中 | 已放宽超时 900→1800s（历史实测 ~947s） |

## 已修复的测试基础设施问题

- `unified_control` 套件超时 900s → 1800s（实测 ~947s，原配置会误判 TIMEOUT）；
- 分片器在每个套件前等待 App 健康（避免 App 重启窗口导致 rc=2 ABORT）；
- `super_agent_batch_check.py` HTTP 超时 90s → 240s（负载下读超时误判）；
- `super_agent_v2_check.py` 直接运行时 stdout/stderr 强制 UTF-8（避免 GBK 编码崩溃）；
- `super_agent_timeline_check.py` 口令每次重读 + 去重检查重试；
- 提交统一走 `scripts/git_commit_serialized.py`（抢锁重试、发布门 BLOCK 区分）。

## 下一步

1. 等 `unified_control` 收尾，确认 1800s 超时下 PASS；
2. 复跑 `batch_stress`（240s 超时）、`unified_route`；
3. 静默窗口复跑 `timeline_aggregation`/`local_priority`；
4. 汇总为 `docs/super_agent_acceptance_sharded_latest.json` 并归档。
