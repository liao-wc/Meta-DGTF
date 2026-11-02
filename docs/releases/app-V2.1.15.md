# App V2.1.15 发布说明（2026-11-02）

> 类型：PATCH（深链路 cloud 默认串行 + 墙钟预算例外）。引擎 V2.2.124 不变。

## 1. 方差研究后的质量优先选择

热岛题同 plan 真实 App 汇总：

| 形态 | 样本 cap | ready | 中位 cap | 墙钟 |
|---|---|---|---|---|
| cloud serial | .900/.8975/.3968/.9056 | 3/4 | **.899** | 640–730s |
| cloud 并行 B | .3482/.925/.3771 | 1/3 | .377 | 345–380s |

- serial 均值 .775、中位 .899、ready 3/4；B 均值 .550、中位 .377、ready 1/3；
- 质量第一 ⇒ 深链路 cloud 默认 **serial**；
- 效率兜底：显式给 `wall_budget_s`/`max_seconds` 时用并行 B（文档记录权衡）。

## 2. 实现

- build_plan：backend=cloud 且 deep_plan 且无墙钟预算 ⇒ engine_mode/parallel=serial；
- 有墙钟预算 ⇒ 保持 B（警告“显式墙钟预算 ⇒ B 换效率”）；
- 实跑 plan 验证：默认 backend=cloud/parallel=serial；带 wall_budget_s=300 时 parallel=B。

## 3. 验证

- App selftest 475/0；fast_gate / 一键验收见最新证据。
