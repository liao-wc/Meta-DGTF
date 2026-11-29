# MCP 通用浏览器接管（2026-11-29）

## 新增 SA MCP 工具

```text
sa_browser_goto(url)
sa_browser_page()
sa_browser_page_click(node_id)
sa_browser_page_type(text)
```

## 真实调用

```text
python scripts/mcp_external_client.py configs/mcp_sa.json \
  sa_browser_goto '{"url":"https://example.com"}'

结果：
ok：true
tool：tabs_new（原 tab_goto 因会话无标签失败）
browser_id：1，tab_id：1
title：Example Domain
url：https://example.com/
```

## 修复

```text
browser_mcp.goto：tab_goto 返回 does not exist 时
自动 tabs_new 新建受控标签并返回 opened_by=tabs_new。
```

## 会话复用

```text
browser_mcp 新增 _session_call：复用同一浏览器 MCP 连接。
同一进程内：
  goto(https://example.com) → ok, opened_by=tabs_new
  dom() → ok=true
即受控标签在多次调用间保持，不再每次新建/丢失。
```

## 测试

test_new_tab_when_tab_missing PASS
live session：goto + dom 同会话通过

## 意义
```text
MCP 不仅能操作桌面窗口/终端，还能直接操真实浏览器导航；
浏览器标签作用域随 MCP 会话，已用新建标签兜底。
```