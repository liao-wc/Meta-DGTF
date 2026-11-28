# IDLE 桌面 MCP 接管（2026-11-29）

## 实机链路

```text
1. desktop_shell：Start-Process pythonw -ArgumentList -m idlelib
2. desktop_windows：IDLE Shell 3.13.15 [102,102,645,625]（当前）
3. desktop_focus：已切换到窗口 IDLE Shell 3.13.15
4. desktop_type：print("MCP_IDLE_OK")
5. desktop_hotkey：enter
6. desktop_capture：tmp/mcp_idle.png（1920x1080，608492 B）
7. desktop_ocr：IDLE Shell 3.13.15 / Python 3.13.15 / File Edit Shell Debug…
8. desktop_type：exit() → enter
9. 弹窗 Kill?（IDLE 退出确认）
```

## 结论

```text
MCP 能启动并操作 IDE（IDLE Shell），
键盘输入与回车真的进入 IDE；
退出确认对话框说明操作真实发生。
```

## 证据

docs/reports/mcp_idle_20261129.png