# App V2.11.134 发布说明

日期：2026-11-13
主题：本机 GUI 自动授权与团队综合质量门

## 背景

- 本机打开 https://127.0.0.1:8765/ 未带 ?t= 时首屏 401：
  未授权：未携带有效访问口令。
- 团队综合验收只检查是否有统一输出，未检查多角度质量。

## 改动

- 本机 GUI 自动授权：
  - 127.0.0.1 / ::1 首屏 GET 非 /api 路径允许匿名加载；
  - 响应自动种 HttpOnly dgtf_token Cookie；
  - 后续同源 API 自动携带 Cookie；
  - 外部/非本机请求仍必须 ?t= 或 Cookie。
- 团队综合质量门：
  - 至少覆盖架构/测试/发布中的 2 个角度；
  - children_done >= 2 且无 fallback；
  - source_count >= 2。
- 新增 super_agent_gui_auth_check.py 并加入全量门禁（22 套）。

## 验证

GUI 自动授权：

gui_auth.loopback_page = PASS
gui_auth.token_cookie = PASS
gui_auth.api_ok = PASS
Cookie: dgtf_csrf / dgtf_token

版本号 2.11.133 → 2.11.134，缓存标记 2.11.134-gui-auth。
