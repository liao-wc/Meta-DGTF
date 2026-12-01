# Meta-DGTF App V2.16.234

## storage 快照自治维护

- autopilot 每3600s 检查 storage_consistency_latest.json 新鲜度。
- 超过1h 自动重跑 storage_consistency_check.py。
- 新增 action=storage 手动验收入口。
- 避免 health 长期因 stale storage 快照报警。
