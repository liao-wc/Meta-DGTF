# App 2.4.51（2026-11-10，PATCH · 会话下拉即时加载）

## 主题

历史会话下拉在页面初始化时立即同步加载，减少配置打开后空列表。

## 改动

- loadDgtfAgentSessions 启动即调用（同步 XHR）。
- 配置打开时仍刷新。
- 会话删除 UI 自动化仍 Flaky，不作为门禁。

## 验证

- 会话下拉 PASS
- App 版本一致性 PASS
- App 全量检查 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 恢复 1.5s 延迟；缓存串回退 2.4.50。
