# App V2.1.04 发布说明（2026-11-02）

> 类型：PATCH（动态后端路由 endpoint 功能门禁）。引擎 V2.2.124 不变。

## 1. /api/router/status 纳入 App selftest 真实 HTTP 校验

- 新增两项功能门禁：
  - `/api/router/status` 返回 200、ok=true、deep/shallow 决策字段与合法 backend；
  - `/api/dashboard.router` 与读数台卡片的数据契约存在；
- 不再只靠源码字样断言，temp App server 实际起服后 HTTP 调用验证。

## 2. 验证

- App selftest **472/0**（新增 2 项）；
- fast_gate / 一键验收见最新证据。
