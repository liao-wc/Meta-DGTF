# MCP 浏览器截图/视觉验收（2026-11-29）

## 新增

sa_browser_screenshot(path)：把当前真实浏览器标签截图为 PNG。

## 结果

```text
ok：true
shot：ok=true，reported_bytes=81775
file：tmp/mcp_browser_shot.png
file_bytes：81775
magic_png：true
尺寸：1513 x 651
```

## 肉眼验收

```text
截图内容为真实的 example.com 示例域名页面：
- 顶部书本图标
- 中文/英文/阿拉伯文/法文/俄文/西班牙文说明
确认是真实浏览器渲染，而不是空白/占位图。
```

## 期间修复

```text
1. MCPClient.call_tool 增加 max_chars 参数；
2. 工具多段 content 时取第一段 JSON 载荷，避免拼段破坏 JSON；
3. 截图使用 8M 字符上限，完整接收 base64。
```

## 证据

scripts/mcp_browser_screenshot_acceptance.py
docs/reports/mcp_browser_screenshot_acceptance_20261129.json
tmp/mcp_browser_shot.png