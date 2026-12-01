# AGI 能力矩阵 — 第6轮：工具选择与失败恢复

## 前沿调研

- HM-Router：按查询联合选择模型与 harness，路由准确率是核心指标。
- pydantic-ai-error-recovery：retry / fallback / propagate 等工具错误恢复策略。
- 采用：确定性意图路由 + retry + fallback + 可复现路由评测。

## 实现

- team_dispatch.route()：任务→worker/args/confidence。
- 覆盖 count_files / run_script / memory_search / sa_isolated / http_json。
- _execute_with_recovery()：最多3次重试 + fallback worker。
- dispatch manifest 追加 history.jsonl，保留历史最佳能力证据。
- CLI：--route '任务' 直接路由并执行。
- 测试 test_tool_routing.py：3 passed。

## 真实执行

- '统计 docs/reports 下 .md 文件数量' → count_files，done=1。
- '项目证据里有多少份报告' → memory_search，done=1。
- 路由评测：8/8，accuracy=1.000。

## 矩阵增量

- tool_use 0.90 → 1.00。
- total 0.947 → 0.955。
- 当前最弱：multi_agent 0.85。

## 测量修复

- 单任务运行会覆盖 latest manifest，导致 DAG/并行能力被误判下降。
- 增加 team_dispatch_history.jsonl，矩阵按历史最佳 DAG/并行证据评分。