# App 2.4.61（2026-11-10，PATCH · 复核修复 CSV）

## 主题

统计 CSV 与最近运行列表加入 review_repairs。

## 改动

- stats.csv 列新增 review_repairs。
- 最近运行显示 repair=N。
- 不改变统计口径。

## 验证

- CSV 表头/行 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除列/显示；缓存串回退 2.4.60。
