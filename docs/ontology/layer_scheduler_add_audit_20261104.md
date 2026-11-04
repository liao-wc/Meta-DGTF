# Add-layer 依赖/圈数审计（零成本）

> decision 题 route 0,1 下模拟 add both/all；验证依赖与重复。

## 结果

- add_order：both → all；
- final_route：0,1,both,all；
- ran：0,1,both,all；
- both_after_0_1=true；
- all_after_both=true；
- no_duplicate=true；
- rounds_default=1（新增层目前补 1 圈，未校准）。

## 边界

- 只验依赖/顺序，不估 token 成本；
- rounds=1 是占位，不代表最优；
- 未真实跑引擎（下一轮 targeted real）。
