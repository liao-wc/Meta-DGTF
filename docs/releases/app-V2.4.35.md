# App 2.4.35（2026-11-10，PATCH · 单次终端）

## 主题

App 配置区新增「终端」，可在工作区根目录执行一条 PowerShell 命令。

## 改动

- POST /api/agent/shell-exec（1–30s 超时，输出截断）。
- App「终端」按钮，prompt 输入命令，输出写配置消息区。
- 单次执行，不保持会话；仍受 App 访问口令保护。

## 验证

- shell-exec echo PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除路由与按钮；缓存串回退 2.4.34。
