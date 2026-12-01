# 新目标第17轮：真实轨迹生成技能

## 发现

- docs-only 自迭代历史生成4条重复候选（hypothesis 不同导致同名不收敛）。

## 修复

- 轨迹技能名改为通用：受控自迭代：docs-only 受控 merge→rollback。
- 退休4条重复候选。
- 重新派生去重得到 skill-cd43756c79。

## 验证

- 证据：merged_ids 2条、rolled_back_ids 2条、rollback 文件不存在。
- 两轮 validate 通过。
- skill-cd43756c79：candidate → active。
- skills：total 30 / active 9 / candidate 4。

## 结论

- 真实任务轨迹→技能候选→真实验证→晋升闭环已建立，且避免候选污染。