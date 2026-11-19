# App V2.15.26（2026-11-19）

## 高风险确认 + 路由 trace
- app_ops 扩到 20 个受控操作：备份恢复、人类签署、App 重启、检查更新。
- 高风险操作标记 confirm/risk=critical；前端执行前 window.confirm，取消则 ack approved=false。
- ack 支持 approved 字段，trace 记录审批结果。
- 普通 run 增加 route_trace_id：backend/DAG/native 候选在 dispatch 前写入 route-*.json。
- 统一 trace API 可查路由候选、不可用后端、选择结果。

## 验证
- SA 全量 431/431
- App 自测 516/0
- App 操作覆盖 15/15 页面 + 20/20 schema