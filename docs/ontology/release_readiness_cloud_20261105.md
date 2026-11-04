# 发版就绪：云终点检查（2026-11-05）

`release_readiness` 新增：
- 读取 `cloud_endpoints_ascend_descend_latest.json`；
- 读取 `cloud_dialectic_final_latest.json`；
- 要求 ascend/descend 的 `goal.reached_end` 与 dialectic 的 `goal.reached_end` 都为 true；
- 输出 `cloud_endpoints_ok`；
- 不完整则加入 blockers。

当前：
- cloud_endpoints_ok=true；
- release_allowed 仍 false；
- blockers 仍为：外部人类盲评 / 外部综合非默认 / 未证前提。

证据：docs/release_readiness_latest.json。
