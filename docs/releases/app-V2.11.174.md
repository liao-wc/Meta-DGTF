# App V2.11.174 发布说明

日期：2026-11-14
主题：全量 25 套 25/25 PASS

## 结果

passed = 25
total = 25
ok = true

## 明细

ui_contract          40.1s  PASS
router               51.9s  PASS
coordinator           1.8s  PASS
session_permissions   7.5s  PASS
llm_key               1.5s  PASS
runtime              11.8s  PASS
browser              15.4s  PASS
gui_auth              1.2s  PASS
dsh_recovery          1.3s  PASS
local_run            53.2s  PASS
no_queue             11.0s  PASS
main_no_queue         1.2s  PASS
send_idempotency      1.0s  PASS
goal_scope            3.5s  PASS
worktree             27.6s  PASS
v2                   16.9s  PASS
team                 43.5s  PASS
team_unify            3.4s  PASS
team_sources          1.0s  PASS
team_aggregation    220.0s  PASS
source_webhook        1.4s  PASS
outbox_webhook        3.6s  PASS
outbox_preflight      1.0s  PASS
github_outbound       2.6s  PASS
feishu_outbound       2.6s  PASS

## 意义

- APP 生产级门禁 25/25；
- 团队真实子会话、真实写入、综合覆盖通过；
- 对话发送异步、幂等、历史保留、视图渲染通过；
- GUI 授权、DSH 恢复、工作树隔离、本地闭环、对外通道全部通过。

## 同时保留

APP 实机两轮 UI 验收（2.11.172）：

page.loaded / draft.restored / click.super_agent_no_switch /
turn1.output / turn2.preserved（2轮2回复）/ turn2.no_waiting /
screenshot 全 PASS，截图 77434B。

版本号 2.11.173 → 2.11.174，缓存标记 2.11.174-full25-pass。
