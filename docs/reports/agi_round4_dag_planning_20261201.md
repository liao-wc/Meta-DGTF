# AGI 能力矩阵 — 第4轮：依赖感知波次调度

## 本轮诊断

- 单个 sa_isolated worker 95s、答错 '1'。
- trace 显示任务被路由到 engine/mission/remote LLM 链路，未调用文件统计工具。
- 根因：LLM 任务链路缺少确定性工具优先策略；本轮不继续堆该路径，改用确定性 worker + DAG 编排。

## 实现

- team_dispatch v2：DAG 波次调度。
  create（含 blocked_by_keys）→ ready 判定 → claim → 并行执行 → complete/block。
  未满足依赖的任务显式 block dependency_not_done。
- 新增 --demo-dag：A→B→C 依赖链。
- 测试：3 passed（parallel/DAG/worker）。

## 真实执行

- DAG-A：统计 .py 文件数。
- DAG-B：依赖 A 后统计 reports .md。
- DAG-C：依赖 B 后运行能力矩阵。
- 结果：done=3，blocked=0，waves=3，dag_used=true。
- manifest：dgtf_memory/agent_console/team_dispatch_latest.json。

## 矩阵增量

- planning 0.60 → 0.90。
- multi_agent 0.80 → 0.85。
- total 0.909 → 0.938。
- 当前最弱：multi_agent 0.85 / memory 0.90。