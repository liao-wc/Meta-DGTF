# 答案可用性可观测（2026-11-04）

- ontology 新增 `answer_available`：answer_summary/decision_trace 是否有非空答案文本；
- App 保真行显示 `有答案 / 无答案`；
- 与 answer_ready 分开：有文本不等于 ready，无文本一定不可用；
- 真实同题产物目前均为 `无答案`。

证据：scripts/test_answer_available.py。
