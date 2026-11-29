# MCP 浏览器交互实测（2026-11-29）

## 已验证

```text
1. sa_browser_goto 打开 https://example.com → ok，tabs_new
2. sa_browser_page 读取 DOM/状态 → ok
3. httpbin 表单页 DOM 可见节点：
   input custname node_id=1
   ... button Submit order node_id=13
4. 同一 MCP 会话内：
   dom() 后 click(node_id=1) → ok，applied=true
   type_text('SA_MCP') → ok，applied=true
```

## 未确认（诚实记录）

```text
1. 输入后重新读 DOM，custname 的 value 属性仍为空；
   DOM 快照不反映实时 value，或输入未真正落到元素。
2. 点击 Submit order 返回 applied=true，
   但页面未跳转，未见回显表单内容。
3. cua_keypress 参数需按 schema 修正（当前 keypress 字段被拒）。
```

## 结论

```text
MCP 浏览器已能真实导航、打开受控标签、读取可见 DOM；
表单级输入/提交尚未达到可验证闭环，
不作为“已完全接管浏览器交互”的证据。
```