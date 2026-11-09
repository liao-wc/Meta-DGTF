# App 2.4.19（2026-11-10，PATCH · 成本估算）

## 主题

App 统计面板加入 token 成本估算（可配置单价）。

## 改动

- 配置新增 price_cny_per_m（￥/百万 token）。
- /api/agent/stats 返回 price_cny_per_m / cost_cny。
- 统计面板显示 cost≈￥x（单价 y/M）。
- 默认 0 = 不估算。

## 验证

- 配置保存/读取 PASS
- stats cost 计算 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 price 配置与 cost 显示；缓存串回退 2.4.18。
