# App V2.11.181 发布说明

日期：2026-11-14
主题：全量 28 套 28/28 PASS

## 结果

passed = 28
total = 28
ok = true

## 明细

ui_contract           6.6s PASS
router                5.2s PASS
coordinator           1.6s PASS
session_permissions   8.1s PASS
llm_key               1.4s PASS
runtime              11.7s PASS
browser              16.1s PASS
gui_auth              1.3s PASS
dsh_recovery          1.6s PASS
local_run            85.8s PASS
no_queue             18.2s PASS
main_no_queue         1.2s PASS
send_idempotency      1.3s PASS
goal_scope            4.1s PASS
worktree             32.4s PASS
v2                   16.8s PASS
team                 40.8s PASS
team_unify            3.5s PASS
team_sources          1.1s PASS
team_aggregation    285.7s PASS
source_webhook        1.9s PASS
outbox_webhook        2.9s PASS
outbox_preflight      1.2s PASS
github_outbound       2.8s PASS
feishu_outbound       4.1s PASS
outbox_credentials    1.2s PASS
experience            1.2s PASS
outbox_configure      1.3s PASS

## 意义

- APP 生产级门禁 28/28；
- 权限缓存、团队角度覆盖修复生效；
- 对话异步/幂等/历史保留/视图渲染通过；
- 长期经验记忆、外部凭证配置安全入口进入门禁；
- APP 实机两轮 UI 验收仍有效（2.11.172，截图 77434B）。

版本号 2.11.180 → 2.11.181，缓存标记 2.11.181-full28-pass。
