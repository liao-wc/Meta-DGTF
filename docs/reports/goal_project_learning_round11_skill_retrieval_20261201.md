# 新目标第11轮：技能检索进入决策

## 问题

- skill_lifecycle._tokens 用不重叠中文2-4字块。
- “覆盖缺口/保持直证门”技能目标命中失败，排名第7，进不了top3。

## 修复

- 中文改为2/3-gram展开，保留ASCII token。
- 测试：test_skill_lifecycle 3 passed。

## 验证

- retrieve(goal,5) 第0名：规则执行：覆盖缺口保持直证门。
- governor.build(goal) 输出包含该技能（HAS_TARGET=True）。
- 决策提示块“可复用技能参考”已注入。

## 状态

- App 2.16.251，重启加载新检索。
- skills total24 / active8 / candidate3。