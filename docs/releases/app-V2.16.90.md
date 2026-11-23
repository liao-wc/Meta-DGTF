# App V2.16.90（2026-11-24）

## 按外部评审清理依赖阻塞
- Day02 短信验证未完成时，post_data 标记 blocked_by=day2_sms。
- Day03 已过门禁但标记 waiting_day2，不把自己当可立即发布。
- 不再把需要先完成 Day02 的动作显示成普通 pending。
- 不新增功能，等用户完成一次本人短信验证。