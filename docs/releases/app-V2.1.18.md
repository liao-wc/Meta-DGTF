# App V2.1.18 发布说明（2026-11-03）

> 类型：PATCH（本地 busy fail-open 仍保留深链路 serial；撤销墙钟预算 hybrid）。引擎 V2.2.124 不变。

## 1. 本地 busy 时深链路退化为 B 的修复

- 现象：本地服务 busy 时 router 提前 fail-open 回 cloud，metrics 丢 deep_plan，
  build_plan 因而用并行 B（低质量）而非深链路 serial；
- 修复：fail-open 返回仍带 `deep_plan=True`，build_plan 深链路 cloud 继续 serial；
- 实测：本地 busy 时 plan 仍 `parallel=serial`（质量第一不因本地忙而降级）。

## 2. 撤销墙钟预算 hybrid（App 2.1.17）

热岛题真实 App 墙钟预算路径：

| 形态 | cap | tokens | 墙钟 |
|---|---|---|---|
| hybrid（idle 等待后触发） | 0.3986 | 451,219 | 725.1s |
| cloud B（同一预算路径） | 0.3713/0.4000 | 370,205/365,747 | 455/445s |

hybrid 质量≈B、墙钟更高、tokens 更多 ⇒ 墙钟预算恢复 cloud B；默认（无预算）仍 serial。

## 3. 验证

- App selftest **476/0**（新增 busy+deep_plan 判别）；
- fast_gate / 一键验收见最新证据。
