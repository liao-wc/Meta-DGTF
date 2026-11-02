# App V2.1.14 发布说明（2026-11-02）

> 类型：PATCH（质量显著性门：默认无显著优势时取低墙钟）。引擎 V2.2.124 不变。

## 1. 问题：hybrid 质量均值优势未达统计显著

n=15：cloud 0.1094±0.0174；hybrid 0.1196±0.0157；CI 重叠；第三轮 0.1062 vs 0.1063 持平。
若仅按均值把 hybrid 设为默认，会以 +15.8% 墙钟换取统计学上不成立的质量增益。

## 2. 显著性门

- 非 `quality_first`：只有 hybrid 质量 **CI 下界 > cloud 均值**（统计上可称更好）才接受更高墙钟，
  否则默认 cloud（墙钟更低）；
- `quality_first=True`：保留原均值/成本/墙钟规则，可选 hybrid；
- 深链路仍默认 cloud；浅链路由证据+显著性门共同决定。

## 3. 验证

- n15 实际点：hybrid CI 下界 0.1039 < cloud 0.1094 ⇒ 默认 cloud；quality_first 仍 hybrid；
- App selftest **475/0**（新增显著性判别）；fast_gate / 一键验收见最新证据。
