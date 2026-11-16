# App V2.11.256 发布说明

日期：2026-11-16
主题：Super Agent 自主循环（跨步自我推进 + App 内启停/观测）

## 之前是什么样

SA 的"自主"是**单次**的：`run_autonomous(task, ...)` 一次跑完 phases 就结束；
App 只有 `/api/agent/autonomous/stream`（一次流式运行）。没有任何机制让一条任务
在"做完一步"之后自己决定下一步，也没有跨步的预算、失败计数与停止原因。

## 现在是什么样

```
idle ─start─▶ running ─continue─▶ running ─预算用尽─▶ done(budget_steps)
                │  │                  │
                │  └─env 不可用─▶ waiting ──恢复──▶ running
                │                     └─超时─▶ blocked(env_unavailable)
                ├─连续失败≥N─▶ blocked(failures)
                ├─连续无进展≥K─▶ paused(no_progress)
                └─目标达成─▶ done(goal_done)
```

- 内核 `autonomy_loop.py` 是**纯状态机**：不 import time、不调 LLM、不碰文件；
- 驱动 `autonomy_driver.py` 负责取环境观察、调执行器、落状态、写流水；
- 停止原因是有限枚举，App 不需要解析文本；
- 默认执行器投递只读本地 mission（deterministic，走本地 GPU，**零 API 成本**）；
- 环境判据 = 本地模型 8773 可达 或 DSH 在跑。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/agent/mission` | 当前状态 + 最近 20 条决策 |
| POST | `/api/agent/mission` | `{"action":"start|pause|resume|stop", ...}` |

`start` 参数：`goal`、`max_steps`（默认 3）、`dry_run`、`tick_s`、`step_timeout_s`。

## 判据

- 11 条状态轨迹（预算/失败/无进展/环境不可用/恢复/不许假装完成）在仿真台；
- 环境不可用**不消耗步数**；`stop` 不得把已完成改写成 blocked；
- 陈旧状态（线程已死）可被接管，不会把后续 `start` 永久锁死。

## 验证（实测）

- 仿真台 10/10；循环矩阵 11/11；fast_gate 32/0；
- API：dry-run 两步 → `done/budget_steps`；pause → paused（3 秒后步数不变）；resume → running；stop → 不再改写终态；
- 真实本地 mission：一步 → `done`，`note=mission ... done`，零 API 调用。

## 未做

- **UI**：只有 API，界面按钮/进度条尚未接（下一步改 `static/app.js` 与 `index.html`）；
- 多任务并行：一次只允许一条未终结任务；
- 执行器升级（写操作/工具链）依赖 P2 的 `ExecutorPort`。
