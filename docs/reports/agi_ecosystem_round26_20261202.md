# AGI 生态闭环 · 第 26 轮：治理闭环

## 1) 面板写操作

- `/api/sa/autonomy/revoke?gate=`；
- `/api/sa/autonomy/finalize?gate=`；
- `/api/sa/autonomy/finalize_due`；
- `/autonomy` 页面自动扫描到期冷却期，并显示撤销/固化按钮。

## 2) 冷静期自动固化

- `冷静期扫描` 任务；
- soak 每轮调用；
- 面板加载时调用 finalize_due；
- 到期自动固化，未到期保持等待。

## 3) 中风险安全门

- `no_hardcoded_secrets`；
- `no_dangerous_dom`；
- 登录/认证/权限需 auth 测试证据；
- 失败 → 交付失败 + 禁止自动签署；
- 输出 docs/RISK_SECURITY_GATE.json/md。

## 4) 高风险真实双身份

```text
高风险复核 <gate> --reviewer alice
  → nonce + pending_second_review
高风险复核 <gate> --reviewer bob --nonce <nonce>
  → double_approved
```

- 同 reviewer 拒绝；
- 无 nonce 拒绝；
- 仍不自动执行危险动作。

## 测试

```text
17 passed
```