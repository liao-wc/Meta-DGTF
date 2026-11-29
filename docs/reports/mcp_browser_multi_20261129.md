# MCP 浏览器单会话多调用验收（2026-11-29）

脚本：`scripts/mcp_browser_acceptance.py`

## 结果

```text
ok：true
protocol：2024-11-05
tools：27（SA MCP 工具总数；另有 4 资源，App 计数 31）

goto：
  ok：true
  opened_by：tabs_new
  tab_id：1
  title：Example Domain
  url：https://example.com/

page：
  ok：true
  tool：dom_cua_get_visible_dom
```

## 实现

```text
scripts/mcp_external_client.py 支持 --multi：
  在一个 MCP 会话中顺序执行多次 tools/call
用于验证受控浏览器标签在会话内复用。
```

## 意义

```text
独立外部客户端可以一次连接：
  打开浏览器页面 → 读取 DOM/状态
不再受“每次调用新会话、标签丢失”限制。
```