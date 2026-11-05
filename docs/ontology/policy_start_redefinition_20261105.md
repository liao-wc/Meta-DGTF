# 三条入口 policy 起点重定义（2026-11-05）

## 新定义
| policy | 固定起点序列 | 终点 |
|---|---|---|
| descend | 1 → 0 | 0 |
| ascend | 0 → 1 | 1 |
| dialectic(descend 入口) | descend→ascend（层 1 → 0 → 1） | all |
| dialectic(ascend 入口) | ascend→descend（层 0 → 1 → 0） | all |

## 实现
- `POLICIES`：`start_layers_by_entry` / `start_policies_by_entry`；
- `start_order(policy, route, dialectic_entry)` 按入口拼前缀；
- `LayerScheduler(dialectic_entry=...)`：
  - 默认 descend；
  - `DGTF_DIALECTIC_ENTRY=ascend` 或 config `actions.dialectic_entry` 切换；
- `entry_route` 保留前缀重复层（dialectic 的 1 或 0）；
- `auto_request` 前缀未完成时只补前缀；
- `DGTF_JUMP_PLAN` 先拼前缀，再放任意中间层；
- `goal.start_completed` 记录前缀是否完成。

## 旧证据
- `layer_scheduler_dialectic_real_20261104.json` 是旧定义（0 起），已标 legacy；
- 新 dialectic 两种入口都尚未真云验证；
- 旧 `both→0→1` 任意层跑不满足新 ascend 起点，标记 legacy。

## 验证
- start_order：三种入口前缀；
- scheduler entry_route：dialectic 两入口；
- policy_start_prefix 门禁；
- 真云 ascend/descend 旧跑仍满足各自前缀；
- dialectic 新定义待真跑。

## 层访问语义（2026-11-05）
- 每次状态机跳转到达的层只跑 1 圈；
- 不再在层内做多圈 0/1/both/all 螺旋；
- 若需同层多圈，由入口路线/状态机再次跳回该层；
- 环境变量 DGTF_LAYER_ONE_ROUND=0 仅用于旧行为调试。

## 真实一轮证据（2026-11-05）
- outputs/20261105_114707；
- layer 1：rounds_run=1 / rounds_cap=1；
- 预算停在前缀完成前；
- 证据：docs/layer_one_round_real_latest.json。

## 路线级重复访问（dry）
- 同一层可由路线/跳转多次访问；
- dry 证据：1,0,1,0,1,0,both,all；
- 每次访问各层 rounds_run=1/rounds_cap=1；
- 不靠层内多圈。

## 嵌套 policy 一轮证据（dry）
- 0,1,1,0,1,0,both,all；
- 每次访问 rounds_run=1；
- policy_frame_push/return 与 jump_policy 存在；
- 说明不同 policy/层可多次跳转，层内不多圈。

## 真云完整 one-round（2026-11-05）
- dialectic descend：1,0,1,both,all；
- start_completed=true，reached_end=true；
- 各层 rounds_run=1/rounds_cap=1；
- 341,658 tokens / 47 calls；
- 答案 unverified；
- 证据：docs/cloud_dialectic_one_round_full_latest.json。

## 小目标多圈（2026-11-05）
- 默认层访问仍为 1 圈；
- 每次跳转/跳 policy/入口切换带 why 小目标；
- 带小目标的本次访问可层内多圈，上限 DGTF_LAYER_SUBGOAL_MAX（默认 3）；
- 小目标解决后停止并回到目标路线；
- 无小目标的默认访问仍只跑 1 圈。
