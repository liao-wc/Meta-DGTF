# 状态驱动的 0/1/both/all 选层（2026-11-04 修正）

> 用户修正：四层按**状态**选择，再按目标路线实现；不再固定 0→1→both→all。
> 本地模型只是辅助，不是主力。

## 1. 选层原则

| 状态 | 选中层 | 不选的层 |
|---|---|---|
| 已知事实/结构可交付 | 1 | 0 不必强行展开；both/all 不硬造 |
| 未知/证据不足/边界 | 0（+1） | both/all 不硬造 |
| 张力/冲突 | both（+上游） | all 只在有整合目标时选 |
| 明确决策/整合目标 | all | 0/1/both/上游按执行前提补 |

- `selected_layers`：状态真正需要的层；
- `execution_route`：按引擎依赖补上执行前提；
- 前提不是“状态需要”，只是执行必需；
- 不再把“固定全跑”当默认。

## 2. 本地模型定位

- 本地模型（0.5B + adapter）**只做辅助**：离线、低敏、无网、低成本场景；
- 主力质量路径仍是云 API；
- 本地模型不参与“选层原则”的判断，选层是状态函数，不是模型大小函数。

## 3. 当前实现

- `dgtf_engine/dgtf_v2/state_selector.py`：纯函数选层 + 执行前提；
- `scripts/test_state_selector.py`：事实/冲突/决策/边界/本地辅助标记；
- **尚未成为默认**：route_policy=state 为 opt-in；App/引擎默认仍多跑共同骨架；
- 接入前必须做同题 A/B（质量、生成性、ready、成本），避免“少跑层=降质”。

## 3.0 三公式 = 默认入口路线（不变）

- 1/ing... 0...&...0 → descend 入口；
- 0/ing... 1...&...1 → ascend 入口；
- 1/ing...0/ing...1...(all) → dialectic 入口；
- 三公式作为默认入口路线**不被状态机改写**；
- 状态机只在运行中按状态动态调整实际选层/跳过，不改公式本身。

## 3.1 App plan 接入（WIP）

- build_plan 现在记录 state_selection（selected/execution/why）；
- 新增 route_policy=state：实际 route 使用状态执行路线；
- 默认仍是 union/preset，route_policy=state 尚未成为默认；
- 这是 opt-in，不是“默认已改”。

## 3.02 引擎调度层融合（WIP）

- 引擎 dispatch 循环已接入 LayerScheduler：
  - 每个 entry 运行前 before_layer，运行后 after_layer；
  - 默认 shadow，只记录“计划跳过”；
  - DGTF_LAYER_SCHEDULER=on 才实际 skip；
  - pack 写入 layer_scheduler.snapshot（entry_policy/entry_route/trace）；
- 三公式入口由 entry_policy 保留，状态机不重写公式。

## 3.15 runtime replay（零成本）

- 20 份/80 entry：qtype-aware 后 planned_skips=19、risk=0（replay）；
- 仍非在线 runtime；
- 证据：layer_scheduler_replay_latest.json；C53 refuted。

## 3.18 protected-layer 复测

- View 对象读取修复；
- 保护规则下 planned_skips=0；
- enforce 继续关闭。

## 3.19 App 可观测

- build_report 输出 layer_scheduler；
- App fidelity 显示 entry_policy/planned_skips/shadow；
- 仅读数，不改变执行。

## 3.20 语义状态信号

- state_signals 分类 0（evidence_gap/honest_unknown/process_cut/unclassified）；
- & 区分 semantic_tension / structural_only；
- all 记录 decision/actions/residual；
- 只读数，不直接支持安全 skip（C69 refuted）。

## 3.21 状态机可增加层

- after_layer 可按状态返回 add：
  - 有张力/决策且缺 both → add both；
  - both 有张力/决策且缺 all → add all；
- 引擎 dispatch 改为队列；
- 默认 shadow 只记录 add，不执行；
- enforce 才 append 到队列并补 rounds。

## 3.22 起点/终点可观测

- ontology sidecar/App 显示 policy、起点→终点、planned skips、added、policy_path；
- 仅读数，不改变执行。

## 3.23 独立保真可观测

- ontology/App 显示逐层 view+contract 的 ok_n/n；
- 不做质量推断。

## 3.24 成本可观测

- ontology/App 显示 tokens/calls、每层 tokens/calls；
- dialectic 216906 tok / 4 层 = 54226.5 tok/层；
- 成本读数不是质量。

## 3.25 policy 建议

- select_policy 按题面建议 descend/ascend/dialectic；
- App plan 写入 traversal_policy_suggestion；
- 仅建议，不自动切换（C104 refuted）。

## 3.2 离线审计

- 最近 20 份：跳过层 10、风险行 0；
- 仅事后审计，不是在线 A/B；C48 refuted。

## 4. 边界

- 选层可减少无必要层，但不能保证质量；
- both/all 被选中有明确状态条件，不靠习惯；
- 任何“固定路线已改完”的说法都是 overclaim；C41 仍 refuted。
