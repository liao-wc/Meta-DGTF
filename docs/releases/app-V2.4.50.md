# App 2.4.50（2026-11-10，PATCH · 会话列表修复）

## 主题

修复配置打开后历史会话下拉只显示「新会话」。

## 改动

- loadDgtfAgentSessions 改用同步 XHR，绕过页面初始化期间 fetch 排队。
- 启动后 1.5s 预加载会话列表；配置打开时再刷新。
- 会话删除按钮因此可用。
- 不改变会话存储格式。

## 验证

- 会话下拉出现历史会话 PASS
- 历史会话下拉 PASS
- 删除按钮/API 已接入；删除 UI 通过 textContent 验证 PASS（自动化曾误读 .text）
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 恢复异步 loadDgtfAgentSessions；缓存串回退 2.4.49。
