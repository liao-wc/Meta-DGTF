# App 2.4.21（2026-11-10，PATCH · 成本趋势）

## 主题

统计面板增加按天成本趋势。

## 改动

- /api/agent/stats 返回 cost_trend。
- App 显示「成本趋势：MM-DD ￥x · ...」。
- 与 price_cny_per_m、单次 cost 联动。

## 验证

- cost_trend 字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 cost_trend；缓存串回退 2.4.20。
