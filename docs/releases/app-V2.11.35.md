# App V2.11.35 发布说明

日期：2026-11-13
主题：路由前等待 DSH 健康缓存预热（避免重启后执行任务误路由到本地）

## 背景

App 重启后 DSH 健康缓存为空（unknown），`_agent_route` 在缓存未预热时把
`dsh_available` 判为 false，于是「检查当前项目状态」这类需要执行的任务被路由到
本地模型（回答质量与一致性都下降），local_sa_e2e 验收因此 FAIL。

## 改动

- `_agent_route`：健康快照不可用时最多等待 3s（10×0.3s）让后台刷新预热缓存；
  仍不可用则用已知 base 做一次 TCP 端口探测兜底。
- 保留原有判据：任务命中执行类关键词且 DSH 可用 ⇒ dsh；否则 local。

## 验证

- `python scripts/local_sa_e2e_check.py` route_ok=true（「检查当前项目状态」→ dsh）。
- 全量验收套件 local_sa_e2e PASS。
