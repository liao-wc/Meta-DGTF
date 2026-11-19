# App V2.15.28（2026-11-19）

## 审批历史 + 多审批人 + 路由动态偏好
- 新增 GET /api/sa/action/approvals：最近审批记录。
- Super Agent 配置页新增「高风险审批历史」列表。
- 配置新增 sa_approvers 映射：审批人 → owner/operator；未知审批人 403。
- ack/approve 的审批人角色必须匹配配置。
- route_preference：在 backend plan 候选链内用 ActionStats backend|name 动态选择；
  unified/run 未显式指定 prefer_backend 时使用。
- route trace 候选增加 backend 分数/n/preferred_by_stats。

## 验证
- SA 全量 432/432
- App 自测 516/0
- 审批历史 UI PASS
- 未知审批人 403 PASS