# App V2.1.16 发布说明（2026-11-02）

> 类型：PATCH（路由读数显示质量 CI95）。引擎 V2.2.124 不变。

## 1. 读数台「动态后端路由」增加质量 CI95

- 卡片显示 cloud/hybrid 的 `quality_ci95`，与 n 一起可判断证据是否显著；
- selftest 功能合同增加 `quality_ci95 > 0` 校验；
- 让默认路由的统计显著性在 UI 可直接看到。

## 2. 本轮墙钟优化实验（均未采用）

- 关闭 judgeable 扩张（target off）：cap 0.40 / 622s / 380.7k，质量明显下降；
- judgeable target=5（串行）：1927.9s / 1.105M tokens，反而更重，中止后续；
- 结论：`min_rounds_judgeable_target=8` 暂保留，墙钟优化需另寻路径（降低层数/缓存/局部并发）。

## 3. 验证

- App selftest 475/0；fast_gate / 一键验收见最新证据。
