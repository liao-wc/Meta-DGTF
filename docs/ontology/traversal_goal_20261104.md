# 三 traversal policy 入口/终点契约（2026-11-04）

> 三公式的起点、终点必须明确；中间 0/1/both/all + policy 可随状态机跳转。

## 契约

| policy | 起点 | 终点 | 中间 |
|---|---|---|---|
| descend | 1 | 0 | 0/1/both/all 可跳 |
| ascend | 0 | 1 | 0/1/both/all 可跳 |
| dialectic | descend 或 ascend | all | 0/1/both/all + policy 可跳 |

- 三公式是默认入口路线，不被工程重写；
- 0/1/both/all 各自独立保真：zero_contract / one_contract / both_argument / all_closure；
- 中间过程可随状态机跳转，但终点必须兑现。

## 当前实现

- dgtf_engine/dgtf_v2/traversal_goal.py：契约 + goal_status；
- LayerScheduler 记录 traversed/goal，should_stop 判断终点；
- 引擎 enforce 到达终点后 break；shadow 只记录；
- 默认 dispatch 仍从 0 开始，不自动按 formula 起点重排（C78 refuted）。
