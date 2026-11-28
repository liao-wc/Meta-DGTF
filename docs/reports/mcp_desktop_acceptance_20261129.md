# MCP 桌面完整实机验收（2026-11-29）

## 工具

```text
desktop_hotkey 新增
desktop_focus 支持“聚焦窗口 <title>”
```

## 实机链路

```text
1. desktop_shell：start notepad
2. desktop_windows：
   *sa_desktop_blank.txt - Notepad [296,144,979,650]（当前）
3. desktop_focus：
   已切换到 window：*sa_desktop_blank.txt - Notepad
4. desktop_click：
   已点击 (785,469) left×1
5. desktop_type：
   已输入 24 字：MCP_MOUSE_KB_OK_20261129
6. desktop_hotkey ctrl+a / ctrl+c
7. desktop_shell Get-Clipboard：
   MCP_MOUSE_KB_OK_20261129
8. desktop_capture：
   dgtf_memory/desktop/shot_20261129_002730.png
   1920x1080，405856 bytes
9. taskkill Notepad PID 3948
```

## App MCP 端点

```text
configs/mcp_desktop.json
tools：13（9 桌面 + 4 资源/提示）
ok：true
```

## 测试

test_mcp_command 3 passed；test_mcp_desktop 1 passed（4 total）