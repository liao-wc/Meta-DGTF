# App V2.16.141（2026-11-28）

## dashboard fidelity 行数裁剪
- claims_rows 543 行 → dashboard 只发前 100 行 + claims_total/claims_truncated。
- 前端显示总数并注明“仅展示前 100 条”。
- 目标：dashboard payload 从 227KB 继续降到 ~130KB。