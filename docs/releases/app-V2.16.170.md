# Meta-DGTF App V2.16.170

## 改进（SA 专属链路）

- 浏览器 MCP 调用可能挂起 60s；unified 入口增加超时保护：
  对 `调用 MCP 工具 sa_browser_goto/new_tab + URL` 直接限时 HTTP 读取标题，
  明确返回“浏览器 MCP 会话超时；已回退 HTTP 读取”，不阻塞用户。

## 实测
```text
调用 MCP 工具 sa_browser_goto，参数 {"url":"https://example.com"}：
  710ms
  kind=app_action，status=done
  标题：Example Domain
  证据：fetch_url
```

## 说明
```text
这不是把浏览器调用伪装成功；
浏览器 MCP 会话挂起仍是缺陷，已在结果中明确标注回退。
```