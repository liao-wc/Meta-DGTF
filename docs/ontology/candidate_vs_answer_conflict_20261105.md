# 候选 vs 正式答案冲突（2026-11-05）

盲评指出 A（ascend）自相矛盾：
- 候选：创造只在被登记的那一刻才成形；
- 正式答案：判据只标记有人决定它是创造，不判创造本身。

## 新增
`answer_candidate_conflicts.detect_conflicts` 增加 `candidate_vs_answer` 对：
- 候选正则：`登记.{0,16}(成形|构成创造)`；
- 答案正则：`(判据|标记|记录).{0,16}(只|仅).{0,8}(标记|记录).{0,24}(不判|不构成|不是).{0,8}创造`；
- 命中即返回 `kind=candidate_vs_answer`。

## 出口修正
保存时若冲突，原来只改 `decision_trace`，现在同时改：
- `result.answer_summary`；
- `result.quality`；
- 三处 `answer_ready` 与 reason 保持一致。

## 验证
用 A 产物离线回放：
- 命中 1 条候选 vs 答案冲突；
- 证明该检测能抓住盲评指出的矛盾。

## 边界
- 只读回放，旧 pack 未追溯改写；
- 不解决 A 的“关系未落定”；
- 不解决 B 的方法替换（B 由 self-defeat 正则处理）。

证据：docs/candidate_vs_answer_conflict_latest.json。
