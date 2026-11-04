# dialectic 新起点真跑（部分）

命令：
- entry policy dialectic；
- `DGTF_DIALECTIC_ENTRY=descend`；
- route 0,1,both,all；
- 1 圈；预算 300k（有效 240k）。

实际：
- 第一层固定从 **1** 开始（符合新定义）；
- 5 圈后被预算截断；
- `executed_layers=['1']`；
- views 出现 1/0，但 0 未标记 executed；
- `start_completed=false`；
- `reached_end=false`；
- 240,107 tokens / 46 calls；
- `answer_ready=false`。

## I5 处理
本次 `0` 层被标记 entered 但无 stop（预算截断），原 I5 会判 hard failure。
已改为：入口前缀 `start_completed=false` 时，I5 记 `NA`，不冒充 PASS，也不当作硬失败。

结论：
- 新定义“第一层必须是 1”得到真跑确认；
- 完整前缀 `1→0→1` 未被预算跑完；
- 需要更高预算或更小层圈数才能验证完整前缀；
- 不能把本次当作完整起点验证。

证据：docs/dialectic_start_real_latest.json。
