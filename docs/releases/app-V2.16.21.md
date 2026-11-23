# App V2.16.21（2026-11-23）

## M5 稳定性与长跑工具
- Policy 对 6 小时内失败的同名目标做抑制，避免自主循环无限重复失败。
- 新增 scripts/self_soak.py：只观察现有 daemon，不另起第二个循环；记录 goals/预算/journal/审计/错误。
- 新增 docs/SA自我模型与自我迭代设计_20261123.md。

## 短跑验证
- 2 分钟/12 采样：errors=0，failed_delta=0，max_active=0。
- 证据：docs/reports/self_soak_smoke_2m_20261123.json。

## 2h 长跑
- 已启动 2h 监控任务（600s? 120min），结果落到 docs/reports/self_soak_2h_20261123.json。
- 长跑通过前 M5 不宣称完成。