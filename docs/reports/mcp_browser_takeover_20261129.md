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

## 测试

test_new_tab_when_tab_missing PASS

## 意义
```text
MCP 不仅能操作桌面窗口/终端，还能直接操真实浏览器导航；
浏览器标签作用域随 MCP 会话，已用新建标签兜底。
```