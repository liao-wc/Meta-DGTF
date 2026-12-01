# 第25轮：对话能力全量稳定化 + 重启限流

## 全量验证

- SA 全套测试：926 passed / 1 skipped / 0 failed（294s）。
- fast_gate：42/42 PASS。
- 对话评测：15/15 PASS（上一轮）。
- 能力矩阵：12/12 = 1.000。
- 链路：effective=12/12，native=11/12，active=12。

## 新修复

- /api/app/restart 增加 1h 最多 3 次限流，持久化 across execv。
  超限 429 + retry_after_s，保留 busy 409。
- guard 的 guardian:restart_rate_limit 已自动结案。

## 当前 guard

- project_ok=false 仅剩 app_restart_hot。
  原因：本轮开发为发布对话能力反复重启 App（自造成）。
  已停止重启；pid_changes_1h 会在 1 小时内自然降下来。
- 开放动作仅 ops:backup_password（人工门）。

## 状态

- App 2.16.340，health warnings=[]，余额 ¥18.15。
- 对话评测 15/15；全套 0 failed。