# App V2.0.98 发布说明（2026-11-02）

> 类型：PATCH（hybrid 后端并行策略）。引擎 V2.2.124 不变。

## 1. hybrid 后端固定串行

同题 hybrid 对比（V2.2.124，热岛题，rounds=2）：

| 并行策略 | cap | tokens | 墙钟 |
|---|---|---|---|
| 串行 | **0.1773** | **193,251** | 524.5s |
| B 并行 | 0.1503 | 217,392 | 513.7s |

结论：串行质量更高、tokens 少 11%，墙钟仅差 ~2% ⇒ 按「质量第一、效率第二」hybrid 固定 serial。

## 2. 实现

- backend_router.parallel_for_backend(backend)：hybrid ⇒ serial；
- build_plan 在 hybrid 选择后覆盖 engine_mode/parallel=serial，backend_route.parallel 可审计；
- App selftest **465/0**（新增 parallel_for_backend 判别）。
