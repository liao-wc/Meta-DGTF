# SA 前沿智能体路线图

## 当前评测（2026-12-03）

```text
内部 33 任务：router 84.8%，loop 100%
外部 SimpleQA n=50：judge 86%，raw exact 6%，extracted exact 68%
真实中断恢复：kill → resume → done
App 路由：agent_loop 1 / dsh 37 / sa_tool 1426（7 天）
```

## 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | 内部 33 任务+基线 | ✅ |
| P1 | 通用工具循环 | ✅ |
| P2 | App /api/agent/loop | ✅ |
| P3 | 多轮记忆/长任务 | ✅ 真实中断恢复 |
| P4 | 外部 benchmark | ✅ n=50 + 抽取 |
| P5 | 可靠性/安全/格式 | 进行中 |

## 下一步

- n=100；
- 抽取用于 App 回答；
- 自动路由质量统计；
- 工具错误恢复回归。