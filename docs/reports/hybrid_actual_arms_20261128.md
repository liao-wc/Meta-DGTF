# 混合 actual arm 统计（2026-11-28）

## 新增

```text
result.meta.planner_arm：deterministic / local
memory engine.planner_arm
memory stats.planner_arms：runs/done
```

## local 臂真实调用

```text
目标：帮我读取 tmp/hybrid_local.txt 并说明内容
status：done，attempts：1
planner_arm：local
hybrid_mode：engine_first
elapsed_ms：31116
answer：file_read B + [继续第二步] shell B
planner_arms：local {runs:1, done:1}
```

## 当前臂统计

```text
planner_arms：deterministic {runs:2, done:2}，local {runs:1, done:1}
hybrid_modes：engine_first avg 7409ms，deterministic_first avg 84ms，evidence_first avg 66ms
```

## 说明

cloud 臂目前没有首调用数据，不伪造；
local 臂真实耗时明显高于 deterministic，符合本地 planner 成本预期。