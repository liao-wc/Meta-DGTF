# App 2.4.31（2026-11-10，PATCH · 缓存趋势）

## 主题

统计面板增加按天缓存趋势。

## 改动

- /api/agent/stats 新增 cache_trend（hits/calls/rate）。
- App 显示「缓存趋势：MM-DD hits/calls (rate)」。
- 与 health/cache_by_tool 联动。

## 验证

- cache_trend 字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 cache_trend；缓存串回退 2.4.30。
