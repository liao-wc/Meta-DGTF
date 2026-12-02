# SA 前沿智能体路线图

## 当前评测

```text
内部 33 任务：router 84.8%，loop 100%
外部 SimpleQA n=400：judge 58.2%，extracted exact 42.0%
真实中断恢复：kill → resume → done
路由质量：agent_loop 4/4 done
```

## 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | 内部 33 任务+基线 | ✅ |
| P1 | 通用工具循环 | ✅ |
| P2 | App /api/agent/loop | ✅ |
| P3 | 记忆/长任务/恢复 | ✅ |
| P4 | 外部 benchmark n=400 | ✅ |
| P5 | 审计/安全/反思 | ✅ |
| P6 | 前沿差距收口 | 进行中 |

## 下一步

- 官方 grader / 官方 benchmark；
- 陌生大型代码库；
- 浏览器/电脑操作；
- 多模态。
