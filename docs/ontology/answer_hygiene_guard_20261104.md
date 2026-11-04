# 答案卫生门拦截验证（2026-11-04）

- 抽出 `answer_hygiene.guard`；
- 引擎在 quality 决策后调用；
- 单测构造“本可 ready + 含模板”的 pack：
  - decision_trace.answer_ready=True；
  - answer 含 ===WEB-NEED===；
  - guard 后 answer_ready=False，reason=答案卫生未过；
- 干净答案：ready 保持 True；
- 证据：scripts/test_answer_hygiene_guard.py。

## 边界
- 这是合成样本，不是真实引擎跑产物；
- 尚未在真实运行中观察到拦截；
- C119 仍 refuted。
