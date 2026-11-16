# Super Agent 任务体系：重复审计与合并方案（2026-11-16）

App 里同时存在 **5 套"任务/自主"概念**，入口分散在面板、配置页、首屏。本文记录审计结论、
已执行的合并，以及剩余步骤。

## 一、现状审计

| # | 系统 | 前端入口 | 后端 | 实际职责 | 与「自主循环」的关系 | 判定 |
|---|---|---|---|---|---|---|
| 1 | **目标（goal）** | 配置页「目标」段 `dgtf-agent-goal-*` | `/api/agent/goal`、`/api/agent/goal/budget`、`/binding` | 长期目标 + 每日轮次/间隔预算 + 暂停恢复 | **同构**：也是"预算 + 多轮 + 可暂停"的推进器 | 重复 |
| 2 | **mission 队列** | 配置页「自主任务」输入框 | `/api/agent/missions`、`mission.py` + `mission_worker` | 一次性任务，落盘排队，worker 领取执行 | 已被自主循环当作**执行器**调用 | 保留为执行器 |
| 3 | **task_queue** | 配置页「队列」段 `dgtf-agent-queue-*` | `/api/agent/queue`、`task_queue.py` + `queue_worker` | 另一条任务队列（团队/批量） | 与 mission 职责重叠 | 待收口 |
| 4 | **closed_loop 队列** | `/api/agent/closed_loop/queue` | 四者闭环派发 | 引擎闭环专用流水线 | 语义不同（不是通用任务） | 不合并 |
| 5 | **autonomous/stream** | 首屏/对话内 | `/api/agent/autonomous/stream|cancel|approve` | 单次流式自主运行（有审批） | 是"一次运行"，不是"跨步任务" | 保留 |
| 6 | **自主循环（新）** | Agent 面板「自主任务」卡片 | `/api/agent/mission`、`autonomy_loop` + `autonomy_driver` | 跨步推进：预算/失败/无进展/环境不可用/目标达成 | —— | 调度器 |

结论：真正重复的是 **1 vs 6**（两个"预算 + 多轮 + 暂停恢复"的推进器）和 **2 vs 3**（两条任务队列）。

## 二、合并原则

一个调度器、一个执行单元、一个观测面：

- **调度器**：`autonomy_loop`（纯状态机）+ `autonomy_driver`（线程/持久化）；
- **执行单元**：`mission`（有 status/attempts/steps，可被任何调度器投递）；
- **观测面**：Agent 面板的「自主任务」卡片（当前任务）+ 配置页「任务记录」（只读历史）；
- **goal 变成 loop 的"长期模式"**：不再是独立推进器，而是 loop 的一种预算配置（间隔 + 每日轮次上限）；
- `task_queue` / `closed_loop` 保留为执行器层的不同 lane，不再各自暴露"启动"入口。

## 三、本步已执行（App 2.11.258）

| 动作 | 位置 | 说明 |
|---|---|---|
| 删「目标」段的 4 个执行按钮 | 配置页 | `开始执行目标 / 暂停 / 恢复 / 暂停切换` 四条全删，替换为「执行入口已合并到 Agent 面板的『自主任务』」+ 跳转按钮 |
| 删「自主任务」输入框与执行按钮 | 配置页 | 该段改名为「任务记录（只读）」，只保留执行器状态与历史列表 |
| 新增跳转 | 配置页 → Agent 面板 | `#dgtf-agent-goal-goto` → `openSheet('view-agent')` 并滚到卡片 |
| 保留 | — | 目标内容编辑/删除、预算设置、goal API、mission API、task_queue API 全部保留（零破坏） |

原则：**先收入口，不动 API**。旧接口继续可用，避免打断任何未知调用方；等 long-term 模式落地后，
再按"调用次数为 0"的证据删接口。

## 四、剩余步骤

1. **goal → loop 长期模式**：`autonomy_driver` 支持 `interval_s` 与 `daily_round_cap`，goal 不再单独起线程；
2. **task_queue 收口**：把 `dgtf-agent-queue-*` 的写入入口收进「自主任务」，只留状态；
3. **删接口**：先加调用计数（`/api/agent/goal` 等），连续 N 天为 0 再删；
4. **多任务并行**：driver 从"单任务"升级为"任务表"，每条有独立预算与停止原因。
