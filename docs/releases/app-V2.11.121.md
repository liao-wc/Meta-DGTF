# App V2.11.121 发布说明

日期：2026-11-13
主题：团队多结果综合验收与全量 14/14

## 改动

- 新增 scripts/super_agent_team_unify_check.py：
  - 精确回复保留；
  - 不同子答案输出全部子结果 + 综合结论；
  - governance.aggregation=multi_result；
  - source_count=3。
- 全量验收脚本加入 team_unify 单元检查。

## 验证结果

全量 14 套：

passed = 14
total = 14
ok = true

明细：

ui_contract / router / coordinator / llm_key / runtime / browser /
local_run / worktree / v2 / team / source_webhook /
outbox_webhook / github_outbound / feishu_outbound 全部 PASS。

团队综合单元：

unify.exact_preserved = PASS
unify.multi_result = PASS
unify.multi_governance = PASS

版本号 2.11.120 → 2.11.121，缓存标记 2.11.121-team-unify。
