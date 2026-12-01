# 第20轮：对话阶段进度反馈 + 评测 11/11

## 新增体验

- 对话/任务阶段实时上报：
  queued → scheduling → remote / local_tool / dsh。
- UI 显示：总调度中 / remote 直连中 / 本地工具执行中 / DSH 执行中，
  并显示已运行秒数。
- 本地工具任务不再误标 DSH。

## 实测阶段序列

任务：统计项目根目录下 .py 文件数量，只回答数字。
  SEQUENCE: scheduling → local_tool
  FINAL: executor=sa_tool, backend=local_fs, 2959

## 对话评测 11/11 PASS（热态）

  pure_chat 1.83s / memory 0.49s / multi-turn 1.63s
  file title 0.36s / python 1.05s / git 1.31s
  file count 0.34s / find 1.05s / latest 4.62s
  file summary 0.97s / code search 3.95s

证据：docs/reports/sa_dialogue_eval_latest.json

## 回归

- fast_gate：42/42 PASS。
- 最近全套：914 passed / 1 skipped / 0 failed。
- App 2.16.334，health warnings=[]，余额 ¥18.96。