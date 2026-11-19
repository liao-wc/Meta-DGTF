# App V2.15.32（2026-11-19）

## 后端熔断器 + 冷却探测 + 熔断面板
- failing_backends 升级为熔断器：首次熔断排除，冷却到期放行一次探测。
- 熔断状态持久化 dgtf_memory/sa_feedback/backend_circuit.json。
- API：GET /api/sa/backends/circuit；POST /api/sa/backends/circuit/reset。
- Super Agent 配置页新增后端熔断状态面板（remote open/n/success/strikes）。
- 实测：remote n=12 success=0 → open；普通对话 3s 级。

## 验证
- SA 全量 452/452
- App 自测 517/0