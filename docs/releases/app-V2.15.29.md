# App V2.15.29（2026-11-19）

## 审批分页/筛选/导出 + 结果卡片 + backend 统计
- 审批历史支持 status=approved/rejected、offset、q 查询，前端筛选/导出 JSON。
- App 操作结果面板按操作类型生成摘要卡片：备份/会话/产物/缓存/版本等。
- 修复 trace_arch 未写 backend|name 统计；现在普通 run 会积累后端成功/延迟。
- route trace 候选增加 score/n/preferred_by_stats。

## 验证
- SA 全量 432/432
- App 自测 516/0