# 发版就绪：新 policy 盲评 blocker（2026-11-05）

`release_readiness` 新增：
- 读取 `docs/blind_ascend_descend/scores_reviewer.json`；
- 取 A/B overall 最大值；
- 若 <4，加入 blocker；

当前：
- A=3；
- B=2；
- blocker：`newest policy blind overall <4 (A=3/B=2)`；
- `release_allowed` 仍 false。

证据：docs/release_readiness_latest.json。
