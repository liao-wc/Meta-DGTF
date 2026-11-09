# App 2.4.47（2026-11-10，PATCH · 持久终端 UI）

## 主题

App 持久终端面板恢复，并修复会话上限卡死。

## 改动

- 恢复「交互」面板与输出/输入/打开/关闭/发送。
- dgtfShellFetch 使用同步 XHR + CSRF，避免异步挂起。
- 会话满 5 个时自动淘汰最旧会话，不再返回 too_many_shell_sessions。
- 单次「终端」保留。

## 验证

- UI E2E：打开/发送/读取/关闭 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除面板与自动淘汰；缓存串回退 2.4.46。
