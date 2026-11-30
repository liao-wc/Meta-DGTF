# 共享浏览器 MCP DOM 闭环修复（Round 136，2026-11-30）

## 根因
```text
tabs_new 之后 selected=false；
dom_cua_get_visible_dom 对未选中标签返回空快照。
直接 browser_mcp 用 tabs_get 后 selected=true，DOM 非空。

另：sa_browser_dom 是“创作者标签”专用，通用页面要用 sa_browser_page。
```

## 修复
```text
browser_mcp.goto：打开成功后调用 tabs_get，确保 selected=true；
sa_mcp_server._sa_browser_page：取 DOM 前再 tabs_get 兜底。
```

## 实测
```text
共享 MCP：
  sa_browser_goto：ok
  sa_browser_page：DOM 177 chars，
    input node_id=1 / button node_id=2
  sa_browser_page_click(1)：true
  sa_browser_page_type：true
  input value=SA_BROWSER_SHARED_OK
  sa_browser_close_tab：true

未闭环：
  sa_browser_click_text("提交") 仍 false，
  按钮点击可按 node_id 完成，按文本点击待修。
```

## 清理
```text
临时 HTTP 服务已关；标签页已关；普通模式未动。
```