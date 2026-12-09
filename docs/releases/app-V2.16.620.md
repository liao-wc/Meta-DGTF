# Meta-DGTF App V2.16.620

## 内容

验证 stale gate 的**完整链路**，并修掉一个静默失效风险。

### 问题

2.16.619 接入 stale gate 时，判据 monkeypatch 了 `SG.Ctx` 并注入固定值，
只验了 `next_ready()` 单点。按「判据要测链不测点」，还没验证
`policy.next_goal() → next_ready() → 相对导入 → Ctx 真实 git` 整条链。

更关键：`next_ready()` 里用了 `from ..stale_goals import` 加 `try/except`。
这正是「接线静默失效」的高发形态——`route_stats` 踩过同一个坑：
无包上下文时相对导入 ValueError，被 except 吞掉，降级为原行为，
看起来在工作其实没生效。

### 链式判据（`scripts/tests_stale_chain.py`，7 项）

不 monkeypatch、不改导入，走真实链路：

- `policy.next_goal()` 选中 `g-e341333e189c`（有效 pending），
  不再选前提失效的 `g-d120b2c11a71`
- `build_task()` 关联选中的目标
- 真实 `goals.json` 的 pending 数前后不变（链式调用只读）
- **顶层加载方式也能跳过失效目标** —— 这条一开始是红的，暴露了真问题

### 修复：双路导入

`goal_store.py` 的导入改为包内相对 + 顶层绝对双路，与 `route_stats` 同口径。
修复前顶层加载会静默降级选到失效目标；修复后两种方式都正确跳过。

### 判据变化

- `tests_stale_chain.py` 7 项（新增第 53 项门禁 `stale_chain`）
- `fast_gate` 52 → **53 项**，全绿

### 门禁

- `fast_gate` **53 / 53**
