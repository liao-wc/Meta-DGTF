# App V2.16.120（2026-11-24）

## 雷达质量轴改用真实答案就绪率
- /api/agent/stats 增加 answer_ready_rate（docs/quality_kpi_latest.json recent.ready_rate）。
- quality_score 优先使用真实 ready_rate，而不是错误率回退 100。
- 当前 ready_rate≈13.1%，雷达质量轴会如实显示 13，不再伪装 100。