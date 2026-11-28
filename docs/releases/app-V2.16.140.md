# App V2.16.140（2026-11-28）

## dashboard fidelity 瘦身
- fidelity.claims_rows 543 行曾占 112KB。
- dashboard 专用视图保留全部行，仅截断 claim/op/evidence 长文本。
- 目标：dashboard payload 从 227KB 继续降到 ~170KB。