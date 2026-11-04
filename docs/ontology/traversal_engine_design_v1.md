# traversal 引擎级调度设计 v1（2026-11-04）

> 先完成设计，不发布；这份文档定义“三种路径如何真正进入引擎”。

## 1. 当前阻塞（实测）

- `--route 1,0,both,all` 实测仍按 `0→1→both→all` 执行（C32 refuted）；
- 引擎串行调度有硬规则：只要 route 含 0，就强制把 0 放到第一位（0-first）；
- 因此 route 只是“跑哪些层”的集合，不是遍历顺序；
- 每个 entry 只保留一个 View，0/1 无法重访 ⇒ dialectic 目前不可表达。

## 2. pass 级计划（已可测试）

`dgtf_engine/dgtf_v2/traversal_plan.py`：

| policy | pass 序列 | 引擎支持 |
|---|---|---|
| ascend | 0 → 1 → both → all | 是（共同骨架，但未标 policy） |
| descend | 1(seed) → 0(descent) → both → all | 否（0-first 硬规则） |
| dialectic | 0 → 1 → both → 0(revisit) → 1(revisit) → all | 否（单 View） |

- 每个 pass 带 `role`（seed/descent/revisit）与 `revisit` 标记；
- `engine_supported=false` 时不得冒充执行。

## 3. 引擎改造要求

1. dispatch 从“entry 集合”升级为 **pass 序列**（允许重复 entry）；
2. 引入 **dependency guard**：descend 的 1-seed 不读 0 池；0-descent 读 1-seed 作为上游；
3. View 从“每 entry 一份”升级为“每 pass 一份 + 合并视图”；
4. 产物记录 `traversal_policy`、`passes`、`executed`；未执行必须 false；
5. 默认策略仍 ascend，新策略先 shadow A/B，不改默认。

## 4. 验收

- pass 计划纯函数测试通过（顺序/重访/未支持标记）；
- 引擎改造后：descend/dialectic 产物 route 顺序与 dispatch 顺序一致；
- 至少一题同题 A/B：质量、生成性、张力保留、ready 率的差异；
- 不达标就回退，不把“能跑”当“更好”。

## 5. 状态

- 设计：已完成；
- pass 计划：已实现并测试；
- 引擎执行：**未实现**（C38 refuted）；
- 不发布、不改默认行为。
