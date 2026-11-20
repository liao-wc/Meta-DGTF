# App V2.16.0（2026-11-20）

## 全局性能优化 Round 38（小接口缓存补齐 + soak 澄清）
- `/api/agent/sa_skills`（30.4ms/13KB，每次重算技能库摘要）→ SWR 60s；
- `/api/agent/learning`（14.8ms/6KB）→ SWR 60s；
- `/api/agent/improvement_actions`（23.6ms，`ensure_actions` 每请求写文件）→
  ensure+list 一起进 30s 缓存；三者均在启动预热中建首值。
- 澄清 Round 37 soak 的 p95 偏高来源：soak 客户端每请求新建 TLS 连接；
  用 keep-alive 复测 29 个接口全部 ≤33ms（1.4MB 的 autonomy/goals 为 33ms）。

## 验证
- 重启后 keep-alive 复测这些接口；跑 fast_gate/app_full_check/系统检查/perf 门。
