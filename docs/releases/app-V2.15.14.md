# App V2.15.14（2026-11-19）

## SA 反馈库显示完整 SA run
- GET /api/sa/feedback 合并 dgtf_memory/super_agent_runs/*/run.json：
  - 显示历史真实 SA run，而不只是有 feedback episode 的 5 条。
  - 过滤 dry/性能基线合成 run。
- 历史 run 也可直接评价；add_human_feedback 会从 run.json 补建 episode。
- UI 一次加载 300 条（当前真实库 21 条），不再只显示前 5/30 条。
- 后端经验 backend_scores/prefer_backend 接入 sa_core 可选后端兜底。

## 验证
- App 2.15.14
- 其它门禁见本轮最终数字
