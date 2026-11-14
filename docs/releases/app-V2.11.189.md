# App V2.11.189 发布说明

日期：2026-11-14
主题：全量 31 套 31/31 PASS

## 结果

passed = 31
total = 31
ok = true

## 明细

ui_contract           6.4s PASS
router               13.9s PASS
coordinator           1.5s PASS
session_permissions   8.7s PASS
llm_key               1.3s PASS
runtime              11.0s PASS
browser              15.7s PASS
gui_auth              1.3s PASS
dsh_recovery          1.6s PASS
local_run           119.1s PASS
no_queue             20.8s PASS
main_no_queue         1.3s PASS
send_idempotency      1.3s PASS
goal_scope            6.4s PASS
worktree             34.2s PASS
v2                   22.8s PASS
team                 43.9s PASS
team_unify            3.5s PASS
team_sources          1.1s PASS
team_aggregation    196.2s PASS
source_webhook        1.6s PASS
outbox_webhook        4.7s PASS
outbox_preflight      1.6s PASS
github_outbound       2.7s PASS
feishu_outbound       3.5s PASS
outbox_credentials    1.2s PASS
experience            1.3s PASS
outbox_configure      1.3s PASS
async_recovery        1.8s PASS
experience_api        1.5s PASS
experience_feedback   1.2s PASS

## 意义

- APP 生产级门禁 31/31；
- 经验反馈闭环进入门禁；
- 异步恢复、外部凭证配置、权限、团队、工作树全部通过；
- 真实浏览器两轮 UI 验收在门禁内 PASS。

版本号 2.11.188 → 2.11.189，缓存标记 2.11.189-full31-pass。
