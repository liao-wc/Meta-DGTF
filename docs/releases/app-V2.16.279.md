# Meta-DGTF App V2.16.279

## 技能检索相关性过滤

- retrieve 只返回与目标 token 相关的技能。
- 无相关技能时返回空，避免 active 状态污染决策提示。
- 检索统计 real relevant_ratio=1.0。
