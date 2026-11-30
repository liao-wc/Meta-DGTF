# 共享浏览器按文本点击修复（Round 137，2026-11-30）

## 问题
```text
共享 MCP sa_browser_click_text 对通用页面返回 false；
它只支持创作者标签的 creator_click_text。
```

## 修复
```text
browser_mcp 新增 page_click_text：
  tabs_get 选中当前标签；
  dom 快照按行匹配文本；
  命中 node_id 后 dom_cua_click。

sa_mcp_server._browser_click_text 优先调用 page_click_text。
```

## 实测
```text
共享 MCP：
  sa_browser_goto：ok
  sa_browser_page：input node1 / button node2
  sa_browser_page_click(1)：true
  sa_browser_page_type：true
  sa_browser_click_text("提交")：true，node_id=2
  sa_browser_close_tab：true
```

## 清理
```text
临时 HTTP 服务已关；标签页已关；普通模式未动。
```