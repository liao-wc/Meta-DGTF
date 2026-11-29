# MCP 浏览器复杂页面导航（2026-11-29）

## 结果

```text
ok：true
goto：ok，focused=true，url=https://httpbin.org/links/5/0
links_loaded：true（DOM 有 node_id=1 链接）
click_ok：true
final_url：https://httpbin.org/links/5/1
click_navigated：true
page_after_ok：true
```

## 覆盖

```text
1. 真实 Edge 打开链接页
2. 读取可见 DOM 并定位链接 node_id
3. 对 DOM 节点执行 click
4. 页面真实跳转到相对链接 /links/5/1
5. 跳转后再读 DOM 成功
```

## 证据

scripts/mcp_browser_nav_acceptance.py
docs/reports/mcp_browser_nav_acceptance_20261129.json