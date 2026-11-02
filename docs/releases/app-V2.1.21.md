# App V2.1.21 发布说明（2026-11-03）

> 类型：PATCH（backend_route 审计回显实际生效机制）。引擎 V2.2.124 不变。

## 1. 修复 fail-open 时审计字段不一致

- 现象：本地 busy fail-open 时 backend_route 固定回显 llm/llm，与实际 plan 的 dual_judge=auto/self_check=auto 不一致；
- 修复：result 的 backend_route 用实际生效 `scm / djm / parallel` 回显；
- 实测：deep 默认 backend=cloud、self_check=auto、dual_judge=auto、parallel=serial，与 plan 完全一致；
- 读数台/审计/路由卡片不再误导。

## 2. 验证

- App selftest 477/0；fast_gate / 一键验收见最新证据。
