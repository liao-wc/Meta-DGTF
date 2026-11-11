# App V2.11.10（2026-11-11，PATCH · 全局单 worker）

## 改动

- mission worker 锁改为全局单实例。
- 修复多 slot worker 并发抢同一任务导致目标轮次 max_attempts 误失败。
- 连续目标轮次 done。

## 验证

- 实际 worker 数：1
- goal 连续 2 次 done：PASS
- App 版本检查：PASS
- 守护/代码门测试：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
