# App V2.1.20 发布说明（2026-11-03）

> 类型：PATCH（读数台真实 App 质量方差卡片）。引擎 V2.2.124 不变。

## 1. 新增「真实 App 质量方差」读数

- `/api/dashboard` 新增 `real_evidence`：从 docs/real_app_evidence_index_20261103.json 计算各形态
  n / cap 均值 / 中位 / min-max / ready 率 / 墙钟均值；
- 读数台新增「真实 App 质量方差」卡片，直接展示 cloud_serial、cloud_B、dual_auto、fact_default_all 的；
- 让质量方差与 ready 率从“散落证据文件”变成默认可见读数，辅助路由/发布决策。

## 2. 验证

- App selftest **477/0**（新增 real_evidence 卡片检查）；
- fast_gate / 一键验收见最新证据。
