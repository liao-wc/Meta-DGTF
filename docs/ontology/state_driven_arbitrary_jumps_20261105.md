# 状态驱动的任意跳转（2026-11-05）

## 背景
上一版只提供显式 `request_jump` / `DGTF_JUMP_PLAN`；
默认自动仍按状态增层，不主动乱跳。

## 新增
`LayerScheduler.auto_request(entry)`：
- 按当前信号给任意层打分；
- 不按 0→1→both→all 顺序；
- 可 0→both、both→all、all→1，甚至 all→0 回跳；
- `DGTF_LAYER_SCHEDULER=on` 时默认开启；`DGTF_JUMP_AUTO=off` 可关闭；
- `max_jumps` 限次，终点仍可补。

## 已验证的跳转
- `0 → both`（张力信号，跳过 1）；
- `both → all`（已有 threads，跳过 1）；
- `all → 1`（终点兜底）；
- `all → 0`（仍有未判定信号，回跳）。

## 边界
- 默认开启（仅 enforce 时），`DGTF_JUMP_AUTO=off` 可关闭；
- 开启后仍受 max_jumps 和终点约束；
- 尚未用真云跑任意顺序组合；
- 这是机制与单元验证，不是语义质量验证。

证据：scripts/test_arbitrary_state_jumps.py。

## policy 跳转落点
- descend → 1；
- ascend → 0；
- dialectic → 0；
引擎会清目标层快照、标 forced、插入当前位置；不是只改标签。

## policy 计划
- `DGTF_POLICY_PLAN=descend,dialectic,ascend`；
- 逐层消费；每次跳到目标 policy 的起点层（descend→1，ascend→0，dialectic→0）；
- 目标层标 forced、清快照；
- trace 记录 policy_queued / jump_policy。

## 真跑边界
- 任意层顺序已真云验证 both→0→1；
- policy plan 尚未真云跑；
- 默认自动跳转可关闭。
