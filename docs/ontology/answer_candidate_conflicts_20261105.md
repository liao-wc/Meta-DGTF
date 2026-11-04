# 候选答案冲突检测（2026-11-05）

- `answer_candidates.extract`：从账本抽候选；
- `answer_candidate_conflicts.detect_conflicts`：候选 vs 元层模式冲突；
- 真实云账本：
  - 候选含「是签字位置怎么摆」；
  - 元层含「不是位置问题，是产量问题」；
  - 检测到 `candidate_vs_meta` 冲突；
- 引擎保存前计算；冲突时 `answer_ready=False`，理由：候选与元层结论冲突，需人工选定。

## 边界
- 模式检测，不是语义理解；
- 只拦“字面矛盾”，拦不住更隐蔽的偷换；
- 冲突不等于候选全错，只说明不能直接当答案。

证据：docs/candidate_conflicts_latest.json。
