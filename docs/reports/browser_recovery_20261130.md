# Browser MCP 恢复与残留清理（2026-11-30）

## 现象
```text
App 主输入真实发送尝试：
  输入后 DOM 节点变 stale；
  重捕获后点击触发 tool_timeout；
  截图/关闭返回超时。
```

## 检查
```text
browser_mcp.status：ok=true，tool_count=32
tabs_list：[]（无受控 tab 残留）
```

## 结论
```text
Browser MCP 已恢复健康；
App 主输入“点击发送”在 DOM stale/超时下未完成；
本地快答 UI 与 API 已分别验收。
```