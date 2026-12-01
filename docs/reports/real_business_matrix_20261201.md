# 真实业务场景矩阵 — 第1轮

| 场景 | 状态 | 证据 |
|---|---|---|
| 用户对话→路由→响应 | 通过 | 214ms，done，owner=sa_self_kernel，backend=sa_core |
| 执行后端 effective 覆盖 | 通过 | 12/12 effective，active12 |
| 守护链路 | 通过 | guard 心跳1.8s，ticks=6011；autonomy心跳3.6s |
| 小SA 链路 | 基线通过 | health/coverage xiaosa_ok=true；待真实任务 |
| 任务调度 | 待测 | — |
| 数据产物 | 待测 | outputs audit 可用 |
| UI/API | 基线通过 | health/coverage API 正常 |
| 外部链路 | 部分 | 余额9.14；DSH MCP 外部阻塞 |

## 场景1详情

- 任务：说明用户对话/守护/小SA三条链路是否可用并给优先建议。
- 21.4 秒? 实际 RUN_MS=214ms（自内核直答），status=done。
- 回答指出 SA 在线、autonomy/guard 心跳正常，并给出 health/验收建议。
- 调用后 health warnings=[]，pending=0。

## 发现

- 自内核状态答复正确但较通用，没有显式逐条回答“用户对话/小SA”链路；
- 作为后续体验优化项，不阻塞业务链路。