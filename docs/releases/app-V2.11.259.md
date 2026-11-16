# App V2.11.259 发布说明

日期：2026-11-16
主题：多任务并行 + 长期模式 + 队列收口

## 多任务

驱动从"单任务文件"改为**任务表**（`dgtf_memory/autonomy/missions.json`）：

- 一次可以起多条任务，最多 **2 条同时 running**，其余排队（waiting）；
- 每条任务独立维护预算、失败计数、无进展计数与 history；
- `GET /api/agent/mission` 返回 `missions` 列表；`POST` 的 pause/resume/stop 支持 `mission_id`（不传则作用于最近一条）。

## 长期模式

`{"recurring": true, "interval_s": 1800, "daily_cap": 6}`：

- 一轮走完不判终态，而是**重新武装**：`status=waiting`，`next_run_at=now+interval`，步数归零，停止原因记 `recurring_rearm`；
- 到点自动转回 running，跑下一轮；
- 每日轮次达 `daily_cap` 则收口，停止原因 `daily_cap`（0 = 不限）；
- 跨日自动清零。

## 队列收口

配置页「任务队列」的**入队 / 优先级**两个写入入口删除，改为只读观测 + 恢复卡住任务；
入队统一走自主任务卡片。

## 旧接口计数

`/api/agent/goal`、`/api/agent/missions`、`/api/agent/queue` 每次命中都累加到
`dgtf_memory/api_usage.json`，并新增 `GET /api/agent/legacy_usage` 读取。
目的：**按证据删接口** —— 连续 N 天为 0 再删，而不是拍脑袋。

## 验证

- 仿真台 12/12：多任务隔离（两条各自步数正确）、长期重新武装（rounds_today 递增、next_run_at 到点）、每日上限收口；
- `node --check` 通过；`fast_gate` 32/0；
- 接口侧：dry-run 起两条 → 各自按预算收口；长期任务一轮后转 waiting。
