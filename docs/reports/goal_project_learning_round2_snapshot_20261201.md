# 新目标第2轮：统一项目学习快照

## 新增

- scripts/project_learning_snapshot.py。
- 汇总覆盖率、learning/feedback/journal、pending/策略、autopilot/self_cycle、skills、iterations。
- 写 docs/reports/project_learning_snapshot_latest.json + dgtf_memory/learning/project_learning_history.jsonl。
- 与上一条历史计算 delta。

## 基线

- coverage 13/14，缺口 dsh_mcp。
- learning=358，feedback=891，journal=3219。
- skills=23（active8/candidate3）。
- iterations 10：merged2/rolled_back1/rejected3/failed4。

## 触发后增量

- feedback run 892。
- self_cycle 95.8，facts_written=3。
- 快照 delta：feedback +1，journal +4，autopilot_cycles +1，coverage 0。

## 结论

- 学习/反馈/迭代已有统一采集与周期增量评估。
- 唯一覆盖缺口仍是 DSH 工具直证。