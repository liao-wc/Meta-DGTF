# App V2.0.95 发布说明（2026-11-02）

> 类型：PATCH（读数台新增能力帕累托图 + 观测图去能力化/自适应）。引擎 V2.2.123 不变；零云 API 运行。

## 1. V2 观测图：改名 + 自适应 x 轴

- 标题/说明改为「质量-成本观测前沿（非能力评测）」，并加注「观测先验，用于调度选档；不代表 Meta-DGTF 能力结论（未独立 A/B）」。
- `_v2_template_pareto` 返回 `x_max`（按数据 max tokens×1.05 取整到 10k）；前端不再固定 0–200k，
  避免当前模板均值最高约 391k 被挤到边缘导致前沿失真。

## 2. 新增「Meta-DGTF 能力帕累托（受控 A/B）」图

- 读数台（dash-stats）新增：质量均值 ±CI95 × tokens 均值；每臂一个点，误差棒=题间方差；
- 数据通路：/api/dashboard 附 capability_pareto + 独立 /api/schedule/capability/pareto；
- 受控协议数据：docs/capability_pareto_20261102.json（同题同参同引擎；route 0,1；固定圈数；web off；3 臂）；
- SVG viewBox + CSS width:100%/height:auto + 窄屏 max-height，自适应容器宽度/高度；
- 数据缺失时图自动隐藏（接口返回 ok=false），不影响读数台其余内容。

## 3. 验证

App selftest **461/0**（新增读数台能力帕累托判别，含 dashboard 数据通路）；fast_gate / 一键验收见最新证据。
