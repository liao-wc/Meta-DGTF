# App 2.4.62（2026-11-10，PATCH · 复核记录）

## 主题

App 查看选中会话的 review/repair/final/done 记录。

## 改动

- GET /api/agent/sessions/reviews?id=
- App「复核记录」按钮，配置消息区显示。
- 保留 review/repair 文本与 review_repairs。

## 验证

- 复核记录 API PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除按钮/路由；缓存串回退 2.4.61。
