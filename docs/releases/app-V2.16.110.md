# App V2.16.110（2026-11-24）

## 雷达图执行/质量回退到系统健康
- agent_stats 增加 data_quality / execution_score / quality_score。
- 无 meaningful_runs 时：执行=100（功能覆盖回退），质量=100（无错误/阻塞回退）。
- 有真实会话时仍用 done_rate/health_score，不掩盖真实数据。
- 雷达图前端优先使用 execution_score/quality_score。