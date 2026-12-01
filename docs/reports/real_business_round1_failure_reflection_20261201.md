# 新目标第1轮：失败反思闭环

## 检索结论（GitHub/前沿）

- awesome-Self-Improving-Agents：真正自我改进必须持久修改 memory/tools/Σ，并让下一次任务从不同起点出发。
- Memento-Skills：结构化 markdown 技能记忆 + Read–Write Reflective Learning + 技能路由。
- Reflexion / Voyager：失败反思写回、技能库复用。

## 落地

- dgtf_super_agent/src/failure_reflection.py：
  失败→症状/原因/修复/验证 结构化教训；token 相关性检索。
- scripts/derive_failure_lessons.py：
  从真实任务失败与自迭代失败派生教训，并向 skill_lifecycle 提出技能候选。
- supervisor_governor 决策提示注入“失败教训参考”。

## 真实数据

- 从 self/iterations 提取 7 条真实失败教训（failed/rejected）。
- 生成 7 条技能候选（部分去重）。
- skills：total 36 / active 9 / candidate 9。

## 验证

- 单测 test_failure_reflection.py：3 passed。
- 相关查询 governor 输出包含“失败教训参考”和匹配症状。
- 无关查询（硬件盘点）不注入失败教训。
- pending=0。

## 发布

- App 2.16.271（反思闭环接入）
- App 2.16.272（相关性过滤）