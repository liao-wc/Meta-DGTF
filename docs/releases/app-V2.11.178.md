# App V2.11.178 发布说明

日期：2026-11-14
主题：全量 27 套 27/27 PASS

## 结果

passed = 27
total = 27
ok = true

## 明细

ui_contract           3.6s PASS
router                2.2s PASS
coordinator           1.4s PASS
session_permissions   2.8s PASS
llm_key               1.4s PASS
runtime               6.8s PASS
browser              14.5s PASS
gui_auth              1.1s PASS
dsh_recovery          1.5s PASS
local_run            57.7s PASS
no_queue             11.4s PASS
main_no_queue         1.1s PASS
send_idempotency      1.3s PASS
goal_scope            2.1s PASS
worktree             26.8s PASS
v2                   19.9s PASS
team                 28.5s PASS
team_unify            3.3s PASS
team_sources          1.0s PASS
team_aggregation    389.1s PASS（children_done=3）
source_webhook        1.2s PASS
outbox_webhook        2.4s PASS
outbox_preflight      1.0s PASS
github_outbound       2.6s PASS
feishu_outbound       2.8s PASS
outbox_credentials    1.2s PASS
experience            1.2s PASS

## 意义

- APP 生产级门禁 27/27；
- 长期经验记忆进入门禁；
- 外部凭证就绪状态可观测；
- 团队高负载下等待子会话并完整综合；
- APP 实机两轮 UI 验证据此仍有效（2.11.172，77434B 截图）。

版本号 2.11.177 → 2.11.178，缓存标记 2.11.178-full27-pass。
