# SA 全栈产品开发能力 · Phase C：需求/架构/验收/任务闭环

## 已实现

- `创建产品 <name>`：
  - README.md；
  - docs/PRODUCT_SPEC.md（人类需求逐条编号 R1...）；
  - docs/ARCHITECTURE.md（技术栈/模块/数据流/回滚）；
  - docs/ACCEPTANCE.md + ACCEPTANCE.json（自动 check + manual 项）；
  - docs/TASKS.json（T1..T4，状态/证据）。
- `验收产品 <name>`：
  - file_exists / text_contains / command / e2e / manual；
  - 自动项必须全过，manual 项保留待人工确认；
  - 结果写回 ACCEPTANCE.json 并输出逐项证据。
- `运行产品任务 <name> T#`：
  - file_exists / command / e2e / manual；
  - 状态与 evidence 写回 TASKS.json。

## 验证

```text
创建产品 demo-prod：ok
验收产品 demo-prod：
  A1-A4 自动 PASS
  A5 manual pending
运行产品任务 T1：PASS
```

- chat 单测：69 passed；
- dialogue eval：43/43 PASS（product_create/product_verify）；
- fast_gate：42/42 PASS；
- App 2.16.377，health=[]。

## 边界

- 需求/架构/验收由人类定义，SA 负责结构化与验证；
- manual 验收不会被自动判过；
- 产品实现/部署仍待 Phase D/E。

## 回滚

- 新增/修改：chat_orchestrator、tests、eval、release；
- 回滚：git revert 本提交 + 发布上一版；
- 产品工作区只写 projects/<name>。