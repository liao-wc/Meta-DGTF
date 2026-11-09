# App 2.4.23（2026-11-10，PATCH · 统计 CSV 导出）

## 主题

App 统计面板支持导出最近运行 CSV。

## 改动

- 新增「导出统计」按钮。
- CSV 列：day/session_id/status/tokens/calls/cache_hits/cost_cny/task。
- recent 行增加 day 字段。
- 浏览器 Blob 下载，无后端文件写入。

## 验证

- App.js 语法 PASS
- stats recent day PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除导出按钮；缓存串回退 2.4.22。
