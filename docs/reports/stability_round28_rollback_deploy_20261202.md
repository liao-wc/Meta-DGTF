# 第28轮：文件回滚部署，对话评测 16/16

## 能力

- 文件精确修改后可回滚：
  - “回滚 <file>”恢复该文件最新备份；
  - 支持多轮上下文中的回滚；
  - executor=sa_tool，backend=local_edit。

## 真实评测（16/16 PASS）

  pure_chat 4.91s / memory 0.38s / multi-turn 1.77s
  file_title 0.46s / followup 0.54s
  python 1.24s / git 1.63s
  file_count 2.71s / find 1.30s / latest 2.65s
  file_summary 0.97s / code_search 4.37s
  multi_file_summary 2.91s / multi_step 0.35s
  file_edit 0.93s / file_rollback 0.64s  ← 新能力

## 回归

- 对话/编排测试：31 passed。
- fast_gate：42/42 PASS。
- 最近全套：926 passed / 1 skipped / 0 failed。
- App 2.16.341，health warnings=[]，余额 ¥17.87。

## Guard 说明

- app_restart_hot 仍为 true：本会话为部署反复重启 App（自造成），
  1h 窗口需要真实时间冷却；当前会话时钟推进不足以等待。
- 已记录为已知自造成项；开放动作仅 ops:backup_password（人工门）。