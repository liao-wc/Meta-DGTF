# App V2.1.02 发布说明（2026-11-02）

> 类型：PATCH（深链路墙钟保护）。引擎 V2.2.124 不变。

## 1. 真实 App 默认链路对比（同题同 plan/route/rounds）

题：一个团队应该先做用户增长还是先做收入？；route 0,1,both,all；rounds auto。

| 后端 | cap | tokens | 墙钟 |
|---|---|---|---|
| hybrid（原默认） | 0.3991 | 291,916 | 405s |
| cloud（llm/llm serial） | **0.4058** | 327,596 | **260s** |

- hybrid 质量 −1.7pp、墙钟 **+56%**，仅 tokens −10.9%；
- 质量第一、效率第二 ⇒ **非 quality_first 的深链路默认回 cloud**；浅链路（route 0,1 + 固定 rounds）仍可用 hybrid。

## 2. 实现

- backend_router 新增 deep_plan 入参：route 含 both/all 或 rounds=auto 视为深链路；
- 非 quality_first 的深链路直接回 cloud（llm/llm），不再选 hybrid；
- build_plan 透传 deep_plan；backend_route 审计理由含“深链路墙钟保护”。

## 3. 验证

- App selftest **469/0**（新增 deep_plan 判别）；
- fast_gate / 一键验收见最新证据；证据 JSON：docs/real_app_default_task_20261102.json、real_app_default_cloud_task_20261102.json。
