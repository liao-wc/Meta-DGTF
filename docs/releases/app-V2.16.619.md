# Meta-DGTF App V2.16.619

## 内容

把 `stale_goals` 检测接入 `GoalStore.next_ready()`，跳过前提已失效的目标。
用户明确授权改执行路径；不改 `goals.json` 真实数据。

### 背景

追查 1346 个目标发现：3 个 pending 里 `g-d120b2c11a71`（脏状态收敛）写于
2026-12-03，前提是"30+ 脏文件"，当前只剩个位数。`next_ready()` 只看
`status == pending`，会选中它空转一轮。

### 实现（`dgtf_engine/sa/autonomy/goal_store.py`）

`next_ready()` 排序后逐个调 `stale_goals.evaluate()`，跳过 `premise_dead`：

- **只读过滤** —— 失效目标仍保持 pending、不写回标记，前提恢复后仍能被选中
- **不饿死正常目标** —— 只跳过 `premise_dead`，done/pending/判定异常照旧
- **可关** —— `DGTF_SA_STALE_GATE=0` 退回旧行为
- **异常降级** —— 判定失败退回原行为，不崩溃
- **全失效返回空** —— 不让 policy 空转，走提案路径

### 真实效果

选中目标从 `g-d120b2c11a71`（前提失效）变为 `g-e341333e189c`（正常 pending）。

### 判据

- `tests_stale_goals.py` 17 项（检测逻辑 + App 服务误伤边界）
- `tests_stale_gate.py` 8 项（跳过 / 只读不写回 / 开关 / 降级 / 全失效）
- `fast_gate` 50 → **52 项**，全绿

### 门禁

- `fast_gate` **52 / 52**
