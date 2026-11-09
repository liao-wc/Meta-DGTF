# App 2.4.24（2026-11-10，PATCH · 统计 CSV 接口）

## 主题

统计 CSV 改为后端接口，便于直接下载与验收。

## 改动

- GET /api/agent/stats.csv。
- Content-Disposition 下载头。
- App「导出统计」直接指向该接口。
- CSV 列：day/session_id/status/tokens/calls/cache_hits/cost_cny/task。

## 验证

- CSV 接口字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 stats.csv 路由；缓存串回退 2.4.23。
