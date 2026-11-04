# policy 子帧返回真跑观察（2026-11-05）

命令：
- entry ascend；
- `DGTF_POLICY_PLAN=descend`；
- route 0,1；
- 250k 预算，实际 197,375 tokens / 39 calls。

实际：
- root ascend 跑完 `0→1`，到达终点 1；
- 触发 policy 跳转 descend；
- 引擎压入子帧，目标终点 0；
- 子路线 `1→0` 两层均已存在快照；
- 子帧以快照方式判定终点 0 到达；
- 返回父路线；
- 根终点 1 已到达；
- `answer_ready=false`（答案为空/一致性不足）。

说明：
- 这是**快照复用**返回，不是重新执行子 policy 的两层；
- 日志证据：`子路线，终点 0`、`子 policy 终点已达（快照），返回父路线`；
- 不能宣称“子 policy 每层都重新执行”。

证据：docs/policy_frame_return_latest.json。
