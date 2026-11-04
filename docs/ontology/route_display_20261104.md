# 路由显示与实际一致（2026-11-04）

- 盲评 v2 发现：descend 产物显化说明写 route=0→1，实际实走 1→0；
- 原因：显化说明用 dispatch.order（请求顺序），未用 layer_scheduler.goal.traversed；
- 修正：优先显示 goal.traversed（实走），请求顺序保留为“请求 …”；
- 测试：scripts/test_route_display.py；
- 旧 descend 产物不会自动重写；C142 仍 refuted。
