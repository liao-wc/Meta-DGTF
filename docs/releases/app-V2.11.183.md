# App V2.11.183 发布说明

日期：2026-11-14
主题：全量 29 套 29/29 PASS

## 结果

passed = 29
total = 29
ok = true

## 明细

ui_contract           5.7s PASS
router               20.6s PASS
coordinator           1.4s PASS
session_permissions  10.2s PASS
llm_key               1.2s PASS
runtime              12.2s PASS
browser              14.6s PASS
gui_auth              1.2s PASS
dsh_recovery          1.3s PASS
local_run           113.6s PASS
no_queue             14.4s PASS
main_no_queue         1.3s PASS
send_idempotency      1.3s PASS
goal_scope            5.1s PASS
worktree             37.9s PASS
v2                   16.7s PASS
team                 44.3s PASS
team_unify            3.8s PASS
team_sources          1.1s PASS
team_aggregation    231.7s PASS
source_webhook        1.5s PASS
outbox_webhook        3.6s PASS
outbox_preflight      1.3s PASS
github_outbound       2.7s PASS
feishu_outbound       2.6s PASS
outbox_credentials    1.3s PASS
experience            1.3s PASS
outbox_configure      1.3s PASS
async_recovery        1.2s PASS

## 意义

- APP 生产级门禁 29/29；
- 真实浏览器两轮 UI 验收在门禁内 PASS；
- 权限、团队、工作树、本地闭环、对话发送、经验记忆、异步恢复全部通过。

版本号 2.11.182 → 2.11.183，缓存标记 2.11.183-full29-pass。
