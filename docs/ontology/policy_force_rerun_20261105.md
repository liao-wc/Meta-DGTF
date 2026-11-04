# 子 policy 强制重跑（2026-11-05）

命令：
- entry ascend；
- `DGTF_POLICY_PLAN=descend`；
- route 0,1；
- 600k 预算，实际 543,317 tokens / 83 calls。

代码：`policy_frame_push` 时保存父 `_results`，清掉子路线层，子帧结束再恢复父结果。

实际：
- root ascend 跑完 0→1；
- 压入 descend 子帧，终点 0；
- 子帧清掉父帧快照 `0/1`（cleared=['1','0']）；
- 子帧重新执行 1 层（trace 出现第二次 run 1）；
- 预算在子帧 0 层之前截断；
- 子帧未到达终点 0，未返回父路线；
- 因此只验证了“强制重跑开始”，没有验证完整返回。

结论：
- 子路线不再直接复用快照；
- 但 600k 仍不足以完成 root + child 两层；
- 完整子帧返回仍需更高预算或更小层圈数。

证据：docs/policy_force_rerun_latest.json。
