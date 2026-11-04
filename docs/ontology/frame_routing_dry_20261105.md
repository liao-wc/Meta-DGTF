# 零成本跳转帧路由验证（2026-11-05）

`DGTF_DRY_LAYERS=1`：层只返回 dry view，不调 LLM；用于验证调度/跳转/返回栈本身。

命令：
- entry ascend；
- `DGTF_POLICY_PLAN=descend`；
- route 0,1；
- 100k 预算，实际 566 tokens（仅前置调用，无层 LLM）。

实际：
- root ascend 执行 0→1；
- 压入 descend 子帧，清 `1/0`；
- 子帧真实执行 1→0（dry）；
- `policy_frame_return`；
- 根终点 1 到达；
- executed_layers `['0','1','1','0']`；
- trace 完整：push(cleared) → 子层 run → return。

结论：
- 跳 policy 后“完成子终点再返回父路线”的**路由语义**已零成本验证；
- 不是语义质量验证；
- 真云仍只观察到部分重跑，未完整返回。

证据：docs/frame_routing_dry_latest.json。
