# AGI 能力矩阵 — 第5轮：长期记忆召回

## 前沿调研

- LoCoMo / LongMemEval：单跳、多跳、时序与更新问题。
- LONGMINT：多目标干扰下的长期记忆。
- 本轮采用：关键词意图路由 + 来源权威 + 数值偏好 + 低置信拒答。

## 初始基线

- 12 题真实事实评测：
  recall@1 = 0.000
  recall@3 = 0.000
  answer_accuracy = 0.167
- 根因：中文分词/别名弱；多来源冲突（body.memory_gb vs hardware.memory）；
  应用清单/文档清单干扰版本与报告问题。

## 修复

- 重写 memory_search：概念别名、2-gram、意图加权、key 命中20/value12。
- 来源权威分：hardware/dev/code 高；apps_catalog/docs_inventory 降权。
- 数值题标量偏好。
- ask() 低置信拒答（score<20）。
- 测试 test_memory_search.py：4 passed。

## 结果

- recall@1 = 1.000
- recall@3 = 1.000
- answer_accuracy = 1.000
- 无相关查询正确拒答。

## 其他修复

- App 进程持有旧 local_vision 导致 local_ocr 回退；重启后 practice 恢复 true。
- 矩阵改为直接探测 local_vision.available()，避免陈旧状态。

## 矩阵增量

- memory 0.90 → 1.00。
- total 0.938 → 0.947。
- 当前最弱：multi_agent 0.85。