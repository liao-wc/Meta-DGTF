# App V2.3.2 发布说明（2026-11-04）

> 类型：PATCH（读数台“初衷保真”卡增加主张明细）。引擎 V2.3.0 不变。

## 1. 主张账本上读数台

- `/api/dashboard.fidelity` 新增 `claims_rows`：每条主张的 ID/状态/内容/证据；
- “初衷保真”卡新增可展开的“主张明细”：机制/部分/思辨状态逐条可见；
- 状态计数保持 mechanism/partial/speculative/metaphor；
- 数据仍来自 docs/claims_ledger.md（Claims Audit 校验证据路径存在）。

## 2. 验证

- App selftest 481/0（dashboard.fidelity 契约扩展 claims_rows）；
- 发布预检已含 fidelity_gate（trace+IntentBench+claims audit）。

## 3. 边界

- 明细是“账本状态”，不是语义正确性证明；
- C4–C7（宇宙/文明/创造/命运）仍为 speculative。
