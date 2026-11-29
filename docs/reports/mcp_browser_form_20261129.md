# MCP 浏览器表单闭环（2026-11-29）

## 结果

```text
ok：true
goto：ok，focused=true
page1_ok：true
input_visible：true（custname）
click_input：true（node_id=1）
typed：true
value_set：true（value="SA_MCP"）
click_submit：true（node_id=13）
final_url：https://httpbin.org/post
submit_navigated：true
```

## 关键修复

```text
1. goto 成功后再 tab_focus，页面动作才会生效；
   未聚焦时 click/type 返回 applied=true 但无效果。
2. 新增 sa_browser_url 工具，可读取当前标签 URL。
3. 独立客户端 --multi 支持 __sleep__，提交后等待跳转。
```

## 验收脚本

```text
scripts/mcp_browser_form_acceptance.py
docs/reports/mcp_browser_form_acceptance_20261129.json
```

## 意义
```text
MCP 已能在真实 Edge 上完成：
打开表单 → 读取 DOM → 聚焦输入 → 填值 → 提交 → 读到 /post
浏览器表单闭环首次通过。
```