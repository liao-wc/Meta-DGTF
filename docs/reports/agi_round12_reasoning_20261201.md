# AGI 能力矩阵 — 第12轮：可验证推理评测

## 前沿调研

- Agentic Frameworks 推理研究：BBH / GSM8K / ARC。
- small-llm-testing：可验证短推理题（算术/多步/逻辑陷阱）区分能力。
- 采用：8 题可判定短推理，真实 LLM 作答 + 精确归一比对。

## 实现

- scripts/reasoning_eval.py：
  计算 / 幂 / 分数 / 三段论 / 日期 / 折扣 / 单位换算。
  并行 4 路，只提取最终答案。
- 测试 test_reasoning_eval.py：2 passed。

## 真实结果

- total=8，correct=8，accuracy=1.000。
- total_ms=1349，total_tokens=292。
- 全部与真值一致。

## 矩阵增量

- reasoning 0.958 → 1.00。
- total 0.990 → 0.994。
- 当前仅剩：multi_agent 0.95 / self_learning 0.973 未满。