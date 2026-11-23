# App V2.16.43（2026-11-23）

## Autopilot 策略调整
- 用户要求：所有提案自动确认/修复，高风险留人工。
- 移除按普通分类（fact_correctness/input_sanity/probe_quality 等）的人工限制。
- 保留人工：P0、安全/凭据/权限/破坏性/system_config 分类、plan 含高风险关键词、placeholder plan、安全评审不通过。
- 守护启动消息同步改为“所有提案自动确认/修复，高风险留人工”。