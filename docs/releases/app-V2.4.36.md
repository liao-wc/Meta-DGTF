# App 2.4.36（2026-11-10，PATCH · 持久终端）

## 主题

持久 PowerShell 终端后端 API（App UI 面板暂缓，单次终端保留）。

## 改动

- dgtf_app/interactive_shell.py：每会话独立 PowerShell 进程 + 读取线程。
- API：shell/open、shell/send、shell/read、shell/close。
- App 暂不暴露持久面板；后端 API 已完成。
- 最多 5 个会话；单次输出 20 万字符上限。

## 验证

- 持久会话 echo PASS（persistent-ok）
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 interactive_shell.py 与相关路由/面板；缓存串回退 2.4.35。
