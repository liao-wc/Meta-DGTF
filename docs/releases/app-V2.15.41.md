# App V2.15.41（2026-11-19）

## 前后端深度动态联调
- 新增 GET /api/super_agent/diagnostics/live：profile/permission/circuit/route/backend_stats 聚合。
- 前端配置页新增动态诊断面板：
  profile、permission、熔断、route.selected、候选链、后端统计。
- 实测：profile=standard · permission=danger-full-access · circuit=chat|remote:open · route.selected=dsh。
- 验证流程改用 quick_round_gate（约 3.3 分钟）替代每轮 full acceptance。

## 验证
- quick gate 目标 PASS
- full acceptance 留到里程碑