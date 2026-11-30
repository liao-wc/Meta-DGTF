# App 主输入发送限制（2026-11-30）

## 尝试
```text
页面 DOM 输入问题：
  “用一句话说明本机 SA 在线状态”

点击发送按钮：
  page_click（node_id）→ stale/timeout
  click_text(“开始深究”)→ tool_timeout

超时后 browser_mcp.status：ok=true
tabs_list：[]（无残留）
```

## 结论
```text
App 主输入“开始深究”点击会触发页面跳转，
Browser MCP 扩展在跳转期无响应，导致 tool_timeout；
这不是 SA 后端失败，SA 本地快答 UI/API 均已验收。

App 主输入真实发送的自动化验收继续受限。

## 追加尝试：Enter 提交

```text
页面输入问题后，桌面热键 Enter；
等待 12s；
/api/sa/sessions 前后不变，未创建新会话；
浏览器 tab 已干净关闭。
```

结论：Enter 不触发 App 主输入发送；主输入自动化发送仍受限。
```