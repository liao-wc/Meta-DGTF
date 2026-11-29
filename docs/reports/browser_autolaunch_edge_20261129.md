# 无 Edge 窗口自动拉起（Round 52，2026-11-29）

## 问题
```text
浏览器 MCP 在完全关闭 Edge 时返回：
  Browser 1 is not available / No current window
导致 goto / 导航 / 表单 / 多标签验收失败。
```

## 修复
```text
browser_mcp.goto 增加自愈：
  检测 does not exist / No current window / is not available；
  调用 _ensure_edge() 真实拉起 Edge（about:blank）；
  再 tabs_new 重试一次。
```

## 验证
```text
先 taskkill 全部 msedge.exe，再调用 browser_mcp.goto：
  ok=true
  opened_by=tabs_new
  title=Example Domain
  url=https://example.com/

随后：
  导航验收：click_navigated=true，page_after_ok=true
  表单验收：final_url=https://httpbin.org/post
  多标签验收：通过
```

## 意义
```text
SA 不再依赖“用户先开 Edge”；
没有浏览器窗口时会自己打开并接管，
眼睛/手能力更接近真正自主。
```