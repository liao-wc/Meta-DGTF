# 真实业务第5轮：数据产物质量

## 场景

- 快车道任务产物的数据产品质量。

## 发现的问题

- 快车道仅写 md，没有任务级 .run.json。
- 产物库只能从文件名猜标题：
  “9af24f 11等于几…”，question/title 不准确。

## 修复

- start_local_answer_task 同时写 .run.json：
  question/mode/source/answer/status/output_name。
- App 2.16.259。

## 真实验收

- 新任务“2+3等于几？”：
  fast_lane=local_arithmetic，status=done。
- 产物库条目：
  title=2+3等于几？，question=2+3等于几？，status=done。
- 产物正文答案=5。
- health 冷启动后有 health_warming，等待后复核。

## 结论

- 快车道产物从“可读”提升为“可检索、可反查、字段准确”。