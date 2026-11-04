# 任意顺序真云执行（2026-11-05）

命令：
- `DGTF_JUMP_PLAN=both,0,1`；
- `DGTF_JUMP_AUTO=off`；
- entry policy ascend；
- 1 圈；预算 400k。

实际结果：
- views 顺序：`both → 0 → 1`；
- `goal.traversed`：`both → 0 → 1`；
- `executed_layers`：`both → 0 → 1`；
- trace：三层均 `显式跳转强制`，不被启发式 skip 拦；
- `all` 被状态机申请，但预算在 all 执行前拦住；
- `reached_end=true`（终点 1）；
- 实际 342,153 tokens / 65 calls；
- `answer_ready=false`（答案为空/预算截断）。

> 注意：本次真跑发生在“ascend 固定 0→1”重定义之前；
> 按新定义，both 不能先于 0/1，故本次运行标记为 legacy。

这证明：
- 中间过程不再按 0→1→both→all；
- `both` 可以第一个跑；
- 终点仍被兑现；
- 任意顺序与终点契约可以同时成立。

修复：
- 显式跳转目标标记 forced，不再被 skip 启发式拦；
- dispatch 合并 effective_order/ran；
- md 实际路线行。

证据：docs/arbitrary_real_run_latest.json。
