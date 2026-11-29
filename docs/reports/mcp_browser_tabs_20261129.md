# MCP 浏览器多标签管理（2026-11-29）

## 新增 MCP 工具

```text
sa_browser_tabs
sa_browser_new_tab(url)
sa_browser_close_tab(tab_id)
```

## 验收结果

```text
ok：true
tab1 新开：tab_id=2
tab2 新开：tab_id=3
打开后标签数：2 → 3
关闭当前 tab3 后：2
标题：Example Domain / httpbin.org/html / Links
```

## 实现

```text
browser_mcp 维护当前 tab_id：
  new_tab 后自动聚焦并更新 current_tab
  close_tab 关闭当前标签后回退 tab_id=1
SA MCP 工具总数：31（+4 资源，App 计数 35）
```

## 证据

```text
scripts/mcp_browser_tabs_acceptance.py
docs/reports/mcp_browser_tabs_acceptance_20261129.json