# 自主循环（Autonomy Loop）

一条任务在 App 进程里自己往下走，不再需要每步人工点一次。

## 三层

| 层 | 文件 | 职责 |
|---|---|---|
| 内核 | `src/autonomy_loop.py` | **纯状态机**：`decide(state, obs) → action`、`apply(state, action, result) → state`。不 import time、不调 LLM、不碰文件 |
| 驱动 | `src/autonomy_driver.py` | 线程 + 持久化：读状态 → 取环境观察 → 调执行器 → 落状态 → 写流水 |
| 接口 | `dgtf_app/server.py` | `GET/POST /api/agent/mission` |

## 状态机

```
idle ──start──▶ running ──continue──▶ running ──预算用尽──▶ done(budget_steps)
                  │  │                   │
                  │  └──env 不可用──▶ waiting ──恢复──▶ running
                  │                      └──超时──▶ blocked(env_unavailable)
                  ├──连续失败≥N──▶ blocked(failures)
                  ├──连续无进展≥K──▶ paused(no_progress)
                  └──目标达成──▶ done(goal_done)
```

停止原因是**有限枚举**，App 侧可直接判断，不需要猜文本。

## 判据（都在 `sim/`，零 API）

| 判据 | 位置 |
|---|---|
| 11 条状态轨迹（预算/失败/无进展/环境不可用/恢复/不许假装完成） | `sim/scenarios_autonomy.py` |
| 每步 history 与 step 自洽、step 不超预算 | 同上 |
| 环境不可用不消耗步数 | `sim/tests_sim.py::test_tick_waits_when_env_down` |
| `stop` 不得把已完成改写成 blocked | `test_stop_keeps_terminal_state` |
| 陈旧状态可被接管（线程死后不锁死） | `autonomy_driver.start()` 的 `stale_restart` 分支 |

## 用法

```bash
# 起一条（dry_run 只验链路，不碰模型）
curl -sk -X POST "https://127.0.0.1:8765/api/agent/mission?t=$TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"action":"start","goal":"检查本地队列并给结论","max_steps":3,"dry_run":true}'

# 查状态 / 暂停 / 恢复 / 停止
curl -sk "https://127.0.0.1:8765/api/agent/mission?t=$TOKEN"
curl -sk -X POST ".../api/agent/mission?t=$TOKEN" -d '{"action":"pause"}'
```

状态落在 `dgtf_memory/autonomy/latest.json`，流水在 `dgtf_memory/autonomy/events.jsonl`。

## 执行器与成本

- 默认执行器：本地 mission 队列（`local_autonomy_mission`，deterministic，**零 API 成本**，走本地 GPU）；
- 环境判据：本地模型 `8773` 可达，或 DSH 在跑（`probe_local_model` / `dsh_client.available`）；
- 不依赖 `agent_console.local_autonomy_status()` —— 它当前因 `No module named 'local_chain'` 恒返回 ok=false。

## 还没做的

- **UI**：目前只有 API，App 界面上的按钮/进度条还没接（要改 `static/app.js` 与 `index.html`）；
- **多任务**：一次只允许一条未终结任务（`start` 会拒绝叠跑）；
- **执行器升级**：默认执行器只投只读 mission，尚不支持写操作与工具链，等 P2 抽 `ExecutorPort`。
