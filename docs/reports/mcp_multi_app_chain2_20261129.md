# 完整多应用 MCP 串联（2026-11-29）

## 新增工具

```text
desktop_open_path  用关联应用打开文件/目录（os.startfile，立即返回）
```

## 实机链路

```text
1. desktop_shell：
   Set-Content -Path tmp/mcp_chain2.txt -Value MCP_CHAIN2_OK_20261129
   → 文件真实存在，内容正确

2. desktop_open_path：
   已打开 D:\Meta-DGTF-道生三阶模型\tmp\mcp_chain2.txt
   → Notepad 窗口：mcp_chain2.txt - Notepad（当前）

3. desktop_focus：已切换
4. desktop_capture：tmp/mcp_chain2.png（1920x1080，351417 B）
5. desktop_ocr：
   MCP_CHAIN2_OK_20261129
```

## 修复

```text
旧问题：MCP shell 启动 GUI 时等待进程，客户端超时
修复：desktop_open_path 用 os.startfile，立即返回，不再等 GUI
```

## 证据

docs/reports/mcp_chain2_20261129.png