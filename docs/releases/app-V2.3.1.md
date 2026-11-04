# App V2.3.1 发布说明（2026-11-04）

> 类型：PATCH（读数台新增“初衷保真”卡）。引擎 V2.3.0 不变。

## 1. 初衷保真上读数台

- `/api/dashboard` 新增 `fidelity`：IntentBench、DGTF-Core trace、Claims Ledger；
- 读数台新增“初衷保真”卡：过程不变量、合法弃权、主张状态一屏可见；
- 数据来源：docs/intent_fidelity_v1.json、docs/dgtf_fidelity_30.json、docs/claims_ledger.md。

## 2. 验证

- App selftest **481/0**；fast_gate 29/29；一键验收 30/0；preflight/pre-tag 全绿；
- probe V2.3.0 整跑 **82/82**（876.0s，282 calls）。

## 3. 边界

- 卡片展示“过程保真”，不评价答案语义质量；
- 宇宙/文明/创造/命运仍标 speculative；IntentBench v1 不是盲测。
