# App V2.0.96 发布说明（2026-11-02）

> 类型：PATCH（默认链路动态后端路由）。引擎 V2.2.124 不变。

## 1. 新能力：受控证据驱动的云/本地/混合后端路由

- 新增 dgtf_app/backend_router.py：读取受控能力帕累托证据（docs/capability_pareto_n5_v124_20261102.json），
  按「质量档 + 本地健康 + hybrid 质量/成本/墙钟」选择：
  - hybrid：质量档、本地不忙、hybrid 质量 ≥ cloud−3pp、tokens 更省、墙钟 ≤1.35×（质量增益≥1pp 时放宽）；
  - cloud：本地不可用/busy、fast 档、证据不足或墙钟超限；
  - local：余额极低且本地有读数时兜底。
- daosheng_mode.build_plan 落 backend_route 审计字段，并把 self_check/dual_judge 档位写入 opts。
- 默认开启；DGTF_BACKEND_ROUTER=0 可回退云主链（安全回退，fail-open）。

## 2. 证据（V2.2.124 n=5 受控 A/B）

| 臂 | 质量均值±CI95 | tokens 均值 | 墙钟 |
|---|---|---|---|
| cloud | 0.1066 ± 0.0312 | 227,646 | 580.8s |
| hybrid | **0.1294 ± 0.0374** | **205,863（−9.6%）** | 688.5s（+18.5%） |
| local | 0.0000 | 57,035 | 446.7s |

## 3. 验证

App selftest **463/0**（新增 backend_router 判别）；fast_gate / 一键验收见最新证据。
