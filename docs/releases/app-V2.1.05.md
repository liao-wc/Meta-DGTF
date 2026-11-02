# App V2.1.05 发布说明（2026-11-02）

> 类型：PATCH（路由读数增强：证据样本量可见 + 合同校验）。引擎 V2.2.124 不变。

## 1. /api/router/status 返回证据 points，读数台显示 n

- 路由读数新增 `points`（cloud/hybrid/local 的 n 与质量均值），读数台卡片显示 `n cloud/hybrid`；
- selftest 功能校验增加 points 合同（cloud n≥3）；
- 让默认路由依据（证据新鲜度/样本量）在 App 读数台直接可见。

## 2. 本轮实验（未采用）

- 本地自省紧凑提示 V2.2.125：probe 82/82，但墙钟 957s、case1/both 质量混合；
  与 V2.2.124 baseline（干净时 715.9s）相比无稳定收益 ⇒ 未发布、文件已删除；
- 本地链/紧凑提示后续在 GPU 空闲时再复核。

## 3. 验证

- App selftest **472/0**；probe V2.2.124 **82/82**（1082.7s，GPU 争用下）；
- fast_gate / 一键验收见最新证据。
