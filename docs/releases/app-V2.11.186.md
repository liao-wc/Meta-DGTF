# App V2.11.186 发布说明

日期：2026-11-14
主题：全量 30 套 30/30 PASS

## 结果

passed = 30
total = 30
ok = true

## 明细

ui_contract           4.8s PASS
router                6.4s PASS
coordinator           1.5s PASS
session_permissions   9.9s PASS
llm_key               1.2s PASS
runtime              18.4s PASS
browser              16.3s PASS
gui_auth              1.4s PASS
dsh_recovery          1.6s PASS
local_run           106.3s PASS
no_queue             17.7s PASS
main_no_queue         1.3s PASS
send_idempotency      1.3s PASS
goal_scope            4.6s PASS
worktree             61.0s PASS
v2                   22.6s PASS
team                 86.3s PASS
team_unify            3.5s PASS
team_sources          1.2s PASS
team_aggregation    342.1s PASS
source_webhook        1.4s PASS
outbox_webhook        3.7s PASS
outbox_preflight      1.4s PASS
github_outbound       5.5s PASS
feishu_outbound       3.5s PASS
outbox_credentials    1.4s PASS
experience            1.4s PASS
outbox_configure      1.6s PASS
async_recovery        1.3s PASS
experience_api        1.3s PASS

## 意义

- APP 生产级门禁 30/30；
- 经验质量评分与查询 API 进入门禁；
- 异步恢复、外部凭证配置、权限、团队、工作树全部通过；
- 真实浏览器两轮 UI 验收在门禁内 PASS。

版本号 2.11.185 → 2.11.186，缓存标记 2.11.186-full30-pass。
