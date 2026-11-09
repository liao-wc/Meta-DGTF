# App 2.4.49（2026-11-10，PATCH · 会话删除）

## 主题

App 可删除选中的 Super Agent 历史会话文件。

## 改动

- agent_console.delete_session：删 trace/session/checkpoint。
- POST /api/agent/sessions/delete。
- App「删除会话」按钮 + confirm。
- session_id 严格校验，非法 ID 拒绝。

## 验证

- 删除 API PASS（3 文件）
- 非法 ID 拒绝 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除按钮/路由；缓存串回退 2.4.48。
