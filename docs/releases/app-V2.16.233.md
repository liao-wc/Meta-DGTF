# Meta-DGTF App V2.16.233（2026-12-01）

## 巡检修复：SA 巡检不再刷队列、不再污染修复提案列表

### 现象（有数据）
- `dgtf_memory/agent_results.jsonl` 里累计 1100+ 条 `kind=sa_patrol` 结果，全部记为
  「未识别任务，只留痕」（results:1140）。
- `dgtf_memory/agent_repair_proposals.md` 的「最近 200 条」窗口被这些巡检留痕占满，
  真正的修复项被挤到看不清。

### 根因
1. `_autopilot_cycle(force=True)` 每轮向 Agent 队列写一条 `sa_patrol`，标题带**秒级时间戳**，
   `agent_bridge.append_task` 的按标题去重因此永远失效。
2. `dgtf_v2/agent_worker.run_once` 没有 `sa_patrol` 分支 → 全落入「未识别任务，只留痕」。
3. `agent_worker.write_proposals` 把队列最近 200 条**不分 kind** 全部写进提案 markdown。

### 修复
- `dgtf_app/server.py`：新增 `_sa_recent_task(kind, ref, window_s)`（只读队列末 400 行，无新状态文件），
  `force` 入队按 `sa_ref=autopilot_cycle` **限频 ≥6h**；窗口内已有同类任务则跳过。
- `dgtf_engine/dgtf_v2/agent_worker.py`：
  - `run_once` 增加 `sa_patrol` 分支 → 「巡检留痕：autopilot 自动闭环（不生成提案）」；
  - `write_proposals` 过滤 `sa_patrol`，不再让巡检留痕挤占修复提案窗口。

### 验证
- `py_compile` 两个文件均通过。
- `agent_worker.write_proposals()` 返回 **n=1**（修复前为 200，全为巡检留痕）；
  `agent_repair_proposals.md` 首条恢复为真实修复项 `[SA修复] prop-1796080500017`。
- 不改自动修复判定逻辑、不删除任何存量数据（历史 1100+ 条仅停止增长）。
