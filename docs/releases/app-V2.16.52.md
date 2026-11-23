# App V2.16.52（2026-11-23）

## SA 记忆参与官方大脑 + 在线心跳
- deepseek_sa 把 memory_summary 注入系统上下文：官方大脑回答时使用已确认的长期记忆（事实数/知识域/技能/自测）。
- 新增 GET /api/self/heartbeat：App PID/版本、Autonomy、Autopilot、反馈轮次、官方、本地眼手、学习事实统一在线快照。
- 新增 test_deepseek_official.py：消息协议、工具 schema、根目录限制、未知工具、记忆上下文 5 项测试。
- 5/5 单测通过；为“真的在线、真的自主”提供可复查心跳。