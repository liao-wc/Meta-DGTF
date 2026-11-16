# App V2.11.118 发布说明

日期：2026-11-13
主题：宽限窗口对齐任务预算（120s → 300s）

## 改动

- dgtf_app/server.py _agent_local_chat_status：宽限窗口 120s → 300s，与本地任务预算 max_wall_seconds=300s 对齐；慢任务（如代码生成，实测 143s）不再被误判“执行中断”。
- 版本 2.11.117 → 2.11.118，缓存串 2.11.118-a。

## 验证

- 修复前：code 用例 143.5s 被误判 interrupted。
- 修复后：通用评测目标 5/5（复跑证据见 docs/super_agent_general_eval_latest.json）。
