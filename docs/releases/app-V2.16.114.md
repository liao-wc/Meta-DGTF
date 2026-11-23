# App V2.16.114（2026-11-24）

## 远程控制速率限制
- remote_control 增加 60 秒/30 动作上限。
- screenshot 计 1 次，input_actions 按动作数计数；超限返回 rate_limited/retry_after。
- 新增单元测试 test_rate_limit。