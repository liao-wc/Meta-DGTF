# 第16轮：任务能力扩展 + 对话评测 9/9 PASS

## 新增本地确定性任务（不依赖 DSH）

- 统计文件数量（目录剪枝 + 120s 缓存）。
- 查找文件（常见路径优先，避免全仓递归）。
- 最新文件（扩展名正确解析，修复误选 json）。
- 读文件标题/行号/行数/列目录。
- python print 算术 AST 沙箱求值。
- allowlist git status/diff/log/rev-parse/branch。

## 真实对话评测（docs/reports/sa_dialogue_eval_latest.json）

9/9 PASS：
  pure_chat          8.38s（冷启动）
  memory_store       2.37s
  multi_turn_memory  1.49s
  local_file_title   0.36s
  local_python_exec  0.74s
  local_git          1.33s
  local_file_count   3.85s
  local_find_file    0.95s
  local_latest_file  3.52s

热态复跑（前 9 项之一修复前）：
  pure_chat 1.64s / memory 1.16s / multi-turn 1.31s /
  file title 0.35s / python 0.36s / git 0.92s / count 2.48s / find 0.35s。

## 稳定性修复

- 槽位只限制 DSH 重任务；纯对话/本地快路不占槽位。
- 槽位等待 180s→20s；/api/agent/local/reconcile 可重置泄漏。
- 文件递归加目录剪枝、时间/数量上限、缓存。

## 回归

- 对话/编排针对性测试：19 passed。
- 最近全套：914 passed / 1 skipped / 0 failed。
- fast_gate：42/42 PASS。
- App 2.16.328，health warnings=[]，余额 ¥19.47。