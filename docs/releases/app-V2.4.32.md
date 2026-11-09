# App 2.4.32（2026-11-10，PATCH · 缓存趋势图）

## 主题

缓存趋势增加 ASCII 柱状图。

## 改动

- 每天一行：MM-DD hits/calls (rate) + 柱。
- 按最大命中率归一到 1-10 个 █。
- 无图表库依赖。

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除缓存柱状图；缓存串回退 2.4.31。
