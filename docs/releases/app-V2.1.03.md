# App V2.1.03 发布说明（2026-11-02）

> 类型：PATCH（动态后端路由可观测）。引擎 V2.2.124 不变。

## 1. 新增 `/api/router/status` + 读数台卡片

- 返回当前余额、能力证据文件/ts、本地健康/忙、以及：
  - `deep`：深链路默认决策（App 2.1.02 起非 quality_first 回 cloud）；
  - `shallow`：浅链路决策（可 hybrid）；含理由与证据来源；
- `/api/dashboard` 同步返回 `router` 字段；读数台新增「动态后端路由」卡片，
  直观显示默认链路当前选云/混合/本地及原因；
- 让“APP-引擎-本地模型-云API”的动态协同可审计、可视化，不再只藏在 plan 内部。

## 2. 验证

- App selftest **470/0**（新增路由读数 endpoint/card 检查）；
- fast_gate / 一键验收见最新证据。
