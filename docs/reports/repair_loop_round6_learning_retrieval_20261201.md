# 续作第6轮：学习资产可对话检索

## 实现

- xiaosa 新增：
  “检索技能：<目标>” → 本地返回技能 name/status/id。
  “查失败教训：<目标>” → 本地返回教训 symptom/status/checks/recurrence。
- 修正优先级：检索意图不被“学习闭环状态”分支截走。
- 单测 test_xiaosa_learning_retrieval.py：2 passed。
- App 2.16.288 → 2.16.289。

## 真实业务验收

- 查失败教训：未知后端
  1137ms，owner=sa_self_kernel，backend=sa_core。
  命中：dispatch 未知后端触发 AttributeError（validated，checks=4）。
- 检索技能：未知后端
  388ms，本地。
  命中：修复教训：未知后端不应触发 AttributeError（active，skill-605e0b4d50）。
- 零外部调用。

## 价值

用户/SA 可直接用自然语言查询学习资产，不必读文件。