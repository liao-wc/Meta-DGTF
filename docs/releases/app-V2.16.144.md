# Meta-DGTF App V2.16.144

## 新增

- `/api/health` 新增 `storage_consistency` 读数：
  读取 `docs/reports/storage_consistency_latest.json`，
  校验目标 / 记忆 / 教训索引 / 审计链 / App 健康五套状态。
- 巡检结果超过 1 小时视为 stale，进入 warnings。

## 背景

Round 153–156 建立了持久化一致性检查与巡检，
本版把它接入健康面板，长时运行时可一眼看到存储漂移。

## 兼容性

- health.ok 判据不变（只进 warnings，不进 critical）。
- 无新增依赖。