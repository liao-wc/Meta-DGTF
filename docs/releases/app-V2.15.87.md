# App V2.15.87（2026-11-20）

## 全局性能优化 Round 15（读数台整页预热落地）
- 把 `_router_status` / `_real_evidence` / `_fidelity_status` 提到模块级，
  读数台整页 builder 才能被启动预热与接口共用同一份 15s 缓存：
  首次打开读数台不再现场聚合（此前启动窗口实测 2.4-3.7s）。
- builder 加进程内锁，预热与首次请求不会并发重复聚合。
- 接口字段不变；异常仍有 JSON 500 兜底。

## 验证
- 函数级：`_dashboard_payload_build` 冷 3,079ms / 暖 123ms（dash.scan 缓存后）；
  加 `_fast_cached` 15s 后接口稳态毫秒级。
- 收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
