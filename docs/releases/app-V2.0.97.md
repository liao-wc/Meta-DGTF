# App V2.0.97 发布说明（2026-11-02）

> 类型：PATCH（后端路由按题型精细化）。引擎 V2.2.124 不变。

## 1. 路由精细化：project 题回云

- 受控 A/B n=5（V2.2.124）逐题结果：4/5 题 hybrid 质量高于 cloud；唯 **project 题**
  hybrid 0.1005 < cloud 0.1433（墙钟 +30%）⇒ project 题不应使用 hybrid。
- backend_router.select_backend 新增 project_related/kind 入参：
  project 题直接回 cloud（llm/llm），其余质量档仍按质量/成本/墙钟条件选 hybrid。
- build_plan 透传 project/题型；backend_route 审计字段保留选择理由。

## 2. 验证

App selftest **464/0**（新增 project 回云判别）；fast_gate / 一键验收见最新证据。
