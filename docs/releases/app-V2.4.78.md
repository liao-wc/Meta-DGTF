# App 2.4.78（2026-11-10，PATCH · 统一历史）

## 主题

App 查看已落盘统一状态历史。

## 改动

- GET /api/agent/fullchain/history
- App「统一历史」列出 session/final/phases/layers/repairs。
- 只读 unified.json，不重建。

## 验证

- history API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除按钮/路由；缓存串回退 2.4.77。
