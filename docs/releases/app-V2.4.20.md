# App 2.4.20（2026-11-10，PATCH · 最近运行成本）

## 主题

统计面板的最近运行列表显示单次 cost_cny。

## 改动

- /api/agent/stats recent 每行增加 cost_cny。
- App 最近列表显示 ￥cost。
- 与 price_cny_per_m 联动；默认 0 时显示 ￥0。

## 验证

- 最近运行 cost 字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 recent cost；缓存串回退 2.4.19。
