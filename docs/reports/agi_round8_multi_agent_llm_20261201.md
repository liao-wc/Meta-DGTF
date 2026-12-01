# AGI 能力矩阵 — 第8轮：低成本 LLM 多智能体并行与共识

## 前沿调研

- Confident Debate (arXiv 2611.09568)：多数投票、平局与同质化错误问题。
- Budgeted Correctness：少量强验证者 + 廉价 worker 群的预算-正确率前沿。
- 采用：双角色 worker 并行 → 答案归一 → 共识验证 → 与真值比对。

## 实现

- scripts/multi_agent_llm.py。
- solver_a（解题者）/ solver_b（独立复核者）并行。
- 归一化 + 多数共识；输出 worker 级延迟/token/答案。
- 测试 test_multi_agent_llm.py：2 passed。

## 真实运行

- 任务：12 逻辑 CPU / 6 物理核心；增加 2 物理核心、每核 2 线程，求逻辑 CPU。
- solver_a = 16（1460ms）。
- solver_b = 16（1514ms）。
- consensus=16，expected_ok=true。
- total_ms=1514，total_tokens=159。
- 余额仅下降约 ¥0.01。

## 矩阵增量

- multi_agent 0.85 → 0.95。
- total 0.961 → 0.969。
- 当前最弱：planning 0.90 / safety 0.90 / perception 0.95。