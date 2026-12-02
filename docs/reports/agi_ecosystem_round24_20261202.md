# AGI 生态闭环 · 第 24 轮：自主运行面板与撤销

## 新增

- `自主运行面板` / `自主审计`：
  - 策略 mode/permissions；
  - auto baselines；
  - auto signed；
  - revoked；
  - decision events；
  - 最近自动决策；
  - 输出 docs/reports/autonomy_dashboard_*.json；
- `撤销自动签署 <gate>`：
  - 仅允许 signed_by=sa_autonomy_policy；
  - gate → revoked；
  - FINAL_ACCEPTANCE_SIGNED.json → .revoked.json；
  - 写 auto_signoff_revoked 审计。

## 实机

```text
自主运行面板：
  mode=autonomous
  auto baselines=1
  auto signed=2
  revoked=1
  decision events={auto_baseline_approve:1, auto_final_signoff:2}
  evidence docs/reports/autonomy_dashboard_20261202_224049.json
```

## 测试

```text
13 passed
```