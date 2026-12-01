# AGI 能力矩阵 — 第1轮基线

## 前沿参考

- GAIA：真实助理任务，需浏览/文件/多步规划。
- AgentBench：OS/DB/Web/游戏环境中的智能体能力。
- ARC-AGI-2/3：抽象推理与交互探索。
- SEAR：区分真实学习与更多尝试的自进化基准。
- awesome-Self-Improving-Agents：记忆/反思/技能合成/自验证四轴。

## 基线

- 总分：0.867（12 域平均）。
- 强项：execution_backends=1.0，self_learning=1.0，self_feedback=1.0，dsh_mcp=1.0。
- 短板：
  - multi_agent 0.35（团队任务为空）
  - planning 0.6（业务待办仍阻塞）
  - perception 0.9（本地 OCR 缺失）

## 本轮增量

- 真实团队任务：
  task-f6889085fd，owner=sa
  create → claim → complete（revision 3）
  result：create->claim->complete 验证通过
- 矩阵重跑：multi_agent 0.35 → 0.6，总分 0.867 → 0.888。

## 产物

- scripts/agi_capability_matrix.py
- docs/reports/agi_capability_matrix_latest.json/md

## 下一轮

- 对最弱 planning/multi_agent 做真实协作增量。
- 尝试本地 OCR 本地化方案（rapidocr 不可用）。