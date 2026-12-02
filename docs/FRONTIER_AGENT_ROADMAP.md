# SA 前沿智能体路线图

## 当前评测（2026-12-03）

```text
内部 33 任务：router 84.8%，loop 100%
外部 SimpleQA n=100：judge 84%，raw exact 4%，extracted exact 60%
真实中断恢复：kill → resume → done
App answer_short：factual 短答字段已验证
```

## 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | 内部 33 任务+基线 | ✅ |
| P1 | 通用工具循环 | ✅ |
| P2 | App /api/agent/loop | ✅ |
| P3 | 多轮记忆/长任务 | ✅ 真实中断恢复 |
| P4 | 外部 benchmark | ✅ n=100 |
| P5 | 可靠性/安全/格式 | 进行中 |

## 下一步

- n=200；
- App 最终回答使用 answer_short；
- 工具错误恢复更多场景；
- 自动路由质量统计。