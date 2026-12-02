# SA 前沿智能体路线图

## 当前评测（2026-12-03）

```text
内部 33 任务：router 84.8%，loop 100%
外部 SimpleQA：n=10，exact 10%，contains 90%
```

## 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | 内部 33 任务+基线 | ✅ |
| P1 | 通用工具循环 | ✅ |
| P2 | App /api/agent/loop | ✅ |
| P3 | 多轮记忆/会话 | ✅ |
| P4 | 外部 benchmark 子集 | ✅ 首跑 10 题 |
| P5 | 可靠性/安全/格式 | 进行中 |

## 外部 benchmark 细节

- SimpleQA 公开 CSV；
- n=10，offset=0；
- exact 1/10，contains 9/10；
- 不是官方 grader；
- 下一步 n=50 + 短答格式。

## 下一步

- 短答格式与答案抽取；
- n=50 外部复测；
- 长任务断点续跑；
- 工具错误恢复回归。