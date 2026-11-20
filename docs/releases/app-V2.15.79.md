# App V2.15.79（2026-11-20）

## 全局性能优化 Round 8（DSH 状态非阻塞 + 资料库/读数台缓存）
- /api/dsh/app_state：running 会话原来同步 RPC（DSH 不在时每次 10s 发现超时），
  改为「缓存 + 后台刷新」，请求立即返回；函数级 9.8s → **4ms**。
- DSH 未运行时的快速失败黑名单 30s → 180s（用户点「重试 DSH」仍清零），
  把每半分钟一次的 10s 阻塞降到每 3 分钟一次。
- 资料库：local_anchors（316ms）、web_hits（389ms）、web_results（284ms）
  按文件 mtime 或 5-10s TTL 缓存；/api/library/local 6.3s → 毫秒级，
  /api/library/web 1.0s → 毫秒级（返回体不变）。
- 读数台/面板只读聚合加 5-10s 缓存：dashboard（637ms）、v2main health/cost/
  history/stats（560-650ms）、fullchain（264ms）、autonomy status/goals（470ms）、
  external/validation（63ms/365KB）、cost_dashboard（2s→10s TTL）。
- /api/agent/stats 加 5s 缓存（250-281ms → 毫秒级）。
- 只加缓存/异步化，不改接口字段与业务语义。

## 验证
- 函数级：_dsh_running_ids 10.7s→1.2ms；_app_state_view 9.8s→4ms；
  library 三项 284-440ms→0-0.7ms。
- 收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
