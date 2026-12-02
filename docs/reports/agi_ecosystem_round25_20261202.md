# AGI 生态闭环 · 第 25 轮：中风险自主 / 面板 / 冷静期 / 高风险复核

## 1) 风险分级

```text
low    无敏感关键词、受支持栈、内部路径
medium 登录/认证/权限/token/上传等可回滚风险
high   支付/删除/云部署/外部发布/不支持栈/越界
```

- 策略 `auto_tiers` 支持 low/medium；high 永不自动。

## 2) 自主运行面板

- `/autonomy` 可视化页面；
- `/api/sa/autonomy/dashboard` JSON；
- 展示策略、自动基线、自动签署、撤销、决策事件。

## 3) 24h 冷静期

- 自动签署状态 `signed_cooling`；
- `cooling_until` 记录；
- `撤销自动签署 <gate>` 冷静期内可撤销；
- `冷静期固化 <gate>` 到期后固化。

## 4) 高风险沙箱 + 双复核

```text
高风险沙箱：<描述>
  → 只生成计划，不执行
高风险复核 <gate> ×2
  → double_approved
  → 仍不自动执行危险动作
```

## 实机验证

```text
风险分级 15 tests PASS
高风险沙箱 double_approved PASS
policy auto_tiers=['low','medium'] cooling_hours=24
/autonomy PAGE 200
```

## 说明

- 面板 API 嵌套返回已修正；2.16.402 重启后验证。