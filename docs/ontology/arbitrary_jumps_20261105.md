# 任意跳转原语（2026-11-05）

## 纠正
旧实现虽然允许 `add` 和 `jump_policy`，但层执行仍走固定队列：
- `add` 只能追加；
- `jump_policy` 默认只在 dialectic 的 1↔0 自动；
- 不能任意插入、回跳、重复。

## 新增
`state_jumps.py`：
- 合法层：0 / 1 / both / all；
- 合法 policy：descend / ascend / dialectic；
- 任意顺序、回跳、重复；
- `max_jumps` 限次；
- 入口 policy 终点仍必须兑现（ascend→1，descend→0，dialectic→all）。

`LayerScheduler`：
- `request_jump(target, why)`：任意层跳转；
- `take_jump()`：引擎取下一个跳转目标；
- `request_policy(target, why)`：任意 policy 跳转；
- trace 新增 `jump_request / jump_blocked`；
- snapshot 新增 `jump_count / pending_jumps`。

引擎：
- 每层结束后若有 pending jump，把目标插到当前位置（可回跳、可重复）；
- 若目标已执行，清快照后重跑；
- `DGTF_JUMP_PLAN=all,0,both,1` 测试/驱动入口；
- 不假设 0→1→both→all 顺序。

## 边界
- 默认自动仍只做状态增层与 dialectic 的 1↔0；任意顺序需状态触发或显式 jump；
- 终点契约仍保留；
- 尚未用真云跑任意顺序组合（成本）；单元与接线测试通过。

证据：scripts/test_arbitrary_jumps.py。
