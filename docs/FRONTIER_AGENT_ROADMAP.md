# SA 前沿智能体路线图

## 当前评测（2026-12-03）

```text
内部 33 任务：router 84.8%，loop 100%
外部 SimpleQA n=150：judge 79.3%，extracted exact 55.3%
真实中断恢复：kill → resume → done
App answer_short：Michio Sugeno 实测
```

## 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | 内部 33 任务+基线 | ✅ |
| P1 | 通用工具循环 | ✅ |
| P2 | App /api/agent/loop | ✅ |
| P3 | 多轮记忆/长任务 | ✅ 真实中断恢复 |
| P4 | 外部 benchmark | ✅ n=150 |
| P5 | 可靠性/安全/格式 | 进行中 |

## 下一步

- n=200；
- 短答字段接入 App 全部 factual 路由；
- 自动路由质量统计；
- 工具错误恢复更多场景。