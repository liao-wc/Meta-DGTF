# 新口径真实复盘（2026-11-04）

ascend 同题重跑（新口径）：
- 无 `clean=True`；
- 无 `达标层 4/4`；
- md 矛盾启发式：0；
- answer_hygiene.clean=true；
- 但 md 仍有危险标记“所有行动”，`md_hygiene.clean=false`；
- 质量仍 unverified、answer_ready=false；
- tokens 86793 / calls 70（与旧跑接近）。

## 结论
- 口径修正确实进入真实新产物；
- 不等于答案质量变好；
- 仍要处理“所有行动”类过程短语与语义矛盾。

证据：docs/after_label_fix_real_latest.json。
