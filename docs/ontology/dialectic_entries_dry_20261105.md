# dialectic 两入口前缀零成本验证（2026-11-05）

`DGTF_DRY_LAYERS=1`，只验证路由，不调层 LLM。

| 入口 | 固定前缀 | 实际 executed | 终点 | tokens |
|---|---|---|---|---|
| descend | 1→0→1 | 1,0,1,both,all | all | 1,257 |
| ascend | 0→1→0 | 0,1,0,both,all | all | 1,256 |

两者：
- `start_completed=true`；
- `reached_end=true`；
- 中间前缀中的重复层被真实重执行（executed_layers 含重复）；
- 之后按 both→all 到终点。

边界：
- 这是零成本路由验证，不是语义质量验证；
- 真云尚未跑完两入口完整前缀；
- 不能把 dry 结果当成真云证据。

证据：docs/dialectic_entries_dry_latest.json。

## 真云起点证据（2026-11-05）
- 运行：outputs/20261105_084911_如何理解创造与秩序的关系.packed.json
- 起点前缀：1→0→1，start_completed=true；
- 实际遍历：1,0,both；未到 all；
- 预算：1,141,897 tokens / 144 calls；
- 答案：unverified。
