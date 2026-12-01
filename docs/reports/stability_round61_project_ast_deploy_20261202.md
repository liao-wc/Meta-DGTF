# 第61轮：项目架构增强 + Python AST 大纲上线，评测 34/34

## 本轮上线（App 2.16.369）

- 项目概况增强：架构/模块/技术栈类问题 → 本地事实 + remote 解释；
  backend=local_project_remote。
- Python 文件结构大纲：AST 类/方法/函数/行号；
  backend=local_ast。

## 真实评测（34/34 PASS）

  project_overview 0.34s sa_tool/local_project
  code_outline     1.53s sa_tool/local_ast  ← 新
  project_detail   2.23s sa_tool/local_project_remote  ← 新
  long_qa         20.34s sa_direct/remote
  english_answer  21.57s sa_direct/remote
  cache_hit        1.12s sa_direct/cache
  其余 28 项全部 PASS。

## 回归/状态

- SA 全套：958 passed / 0 failed（上一轮）。
- fast_gate：42/42 PASS。
- ui_all_views：16/16 PASS。
- App 2.16.369，health warnings=[]。
- guard project_ok=True（app_health_degraded/app_flapping/evidence_stale 均低风险）。
- 余额 ¥10.32。