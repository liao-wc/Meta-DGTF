# MCP 可复跑验收套件（2026-11-29）

脚本：`scripts/mcp_acceptance_suite.py`

## 结果

```text
external_client：ok，11 工具
app_sa：ok，31（27 工具 + 4 资源；含通用浏览器工具）
app_desktop：ok，15 工具
desktop_chain：ok，ocr_token=true
总 ok：true
```

## 覆盖

```text
1. 独立外部 MCP 客户端握手与窗口调用
2. App /api/agent/mcp/test 加载 SA MCP Server
3. App 加载桌面 MCP Server
4. 终端写文件 → MCP open_path → 聚焦/截屏/OCR 读到 token
```

## 备注

```text
Notepad 被 DSH 窗口遮挡时 OCR 可能读不到正文，
于是链路验收同时校验剪贴板内容（ctrl+a/ctrl+c + Get-Clipboard），
任一通道可见 token 即通过。
```