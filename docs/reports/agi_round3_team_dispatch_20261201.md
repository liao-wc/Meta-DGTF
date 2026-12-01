# AGI 能力矩阵 — 第3轮：团队并行编排

## 前沿调研

- Agensh：去中心化 worker、共享工作区、自组织协作。
- swarm-cc：任务 DAG、依赖声明、并行 worker、verifier 汇总。
- 采用：共享任务板 + 并行 worker + 结果回填 + 失败 block。

## 实现

- 新增 dgtf_super_agent/src/team_dispatch.py。
- Worker 注册：count_files / http_json / run_script / sa_isolated。
- dispatch()：create→claim→并行执行→complete/block，写 manifest。
- CLI：--demo / --tasks-json / --max-workers。
- 测试 test_team_dispatch.py：2 passed。

## 真实执行

- demo 两个 worker 并行：
  1) 统计项目 .py 文件数
  2) 统计 docs/reports .md 文件数
- 结果：done=2，blocked=0，parallel_workers=2。
- manifest：dgtf_memory/agent_console/team_dispatch_latest.json。

## 试验记录

- 单个 sa_isolated worker 实测 95s，答案错误（1），成本高。
- 本轮不将其作为默认；保留适配接口，后续单独优化。

## 矩阵增量

- multi_agent 0.60 → 0.80。
- total 0.892 → 0.909。
- 当前最弱：planning 0.6（业务外部内容缺口）。