# App V2.16.109（2026-11-24）

## 修复雷达图被陈旧空会话拉成 0
- /api/agent/stats 增加 meaningful_runs：只算有 task/status/tokens/calls 的真实会话。
- 没有真实会话时，雷达执行分回退到功能实现率，质量分回退到错误/阻塞率健康值。
- 有真实会话时仍按 done_rate/health_score 计算，不掩盖真实数据。