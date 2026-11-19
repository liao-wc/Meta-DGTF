# App V2.15.31（2026-11-19）

## 动态排除失败后端
- 新增 failing_backends：样本 n>=4 且成功率 <35% 的后端加入本轮 exclude_backends。
- dispatch 前执行，避免反复失败重试。
- 实测：backend|remote n=7 ok=0 → excluded_by_ctx；route selected=dsh。
- 普通对话耗时从 remote 超时链约 45s 降到 3–4s（同任务实测）。
- 新增 backend_exclude 证据 docs/reports/backend_exclude_20261119.json。

## 验证
- SA 全量目标 437/437
- App 自测 516/0