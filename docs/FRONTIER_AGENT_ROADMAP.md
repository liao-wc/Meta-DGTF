# SA 前沿智能体路线图

## 当前评测（2026-12-03）

```text
内部 33 任务：router 84.8%，loop 100%
外部 SimpleQA n=400：judge 58.2%，extracted exact 42.0%
真实中断恢复：kill → resume → done
反思校验：verify=True 已接入
```

## 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | 内部 33 任务+基线 | ✅ |
| P1 | 通用工具循环 | ✅ |
| P2 | App /api/agent/loop | ✅ |
| P3 | 多轮记忆/长任务 | ✅ |
| P4 | 外部 benchmark | ✅ n=400 |
| P5 | 可靠性/安全/反思 | ✅ |

## 下一步

- 路由质量；
- 错误恢复；
- 最终 gap report。