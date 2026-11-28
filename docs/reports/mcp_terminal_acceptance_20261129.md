# 终端桌面 MCP 接管（2026-11-29）

## 实机链路

```text
1. desktop_shell：
   Start-Process powershell -NoExit -Command Write-Host READY_MCP_TERMINAL
2. desktop_windows：
   Windows PowerShell 5.1 [172,179,1199,616]（当前）
3. desktop_focus：已切换到窗口 Windows PowerShell 5.1
4. desktop_type：echo MCP_TERMINAL_OK
5. desktop_hotkey：enter
6. desktop_capture：tmp/mcp_terminal.png（1920x1080，302971 B）
7. desktop_ocr：
   PS D:\Meta-DGTF-道生三阶模型> echo MCP_T…
8. desktop_type：exit → enter
9. desktop_windows：PowerShell 窗口已消失
```

## 结论

```text
MCP 可以启动、聚焦、输入、执行并退出终端应用；
OCR 读到真实 PowerShell 命令回显。
```

## 证据

docs/reports/mcp_terminal_20261129.png