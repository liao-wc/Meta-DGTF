# App V2.15.30（2026-11-19）

## 路由偏好只作用于候选链 + 审批筛选 E2E
- 移除全局 preferred_backend 直接写入 ctx：避免把不在候选链的后端塞给 plan。
- route_preference 只在本次 plan 候选链内按 backend|name 成功率/延迟选择。
- 新增候选链动态偏好单测（fake registry + ActionStats）。
- 审批历史筛选/导出 UI 浏览器 E2E：filter_exists/export_exists/filtered 全 PASS。
- backend 统计实测：backend|sa_core n=4 ok=4；backend|remote n=1 ok=0。

## 验证
- SA 全量 435/435
- App 自测 516/0