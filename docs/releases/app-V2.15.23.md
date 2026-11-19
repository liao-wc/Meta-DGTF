# App V2.15.23（2026-11-19）

## ActionRuntime 继续完善
- 有限多轮 tool loop（复合/联动最多 2 轮，最多 4 个动作）。
- command_policy：whitelist 与 DSec-lite sandbox 统一入口；/api/sa/action/run 支持 command_mode。
- app_actions 每个动作唯一 id，修复“已执行但不打开面板”。
- 普通 backend/DAG/native run 纳入 action trace：pipeline 写 arch-<run_id>.json。
- run.json 增加 action_trace_id；ActionStats 记录 arch|mode。
- /api/sa/action/trace 可查普通 run 的 trace。

## 验证
- SA 全量 409/409
- App 自测目标 511/0