# DSH 巡检报告 · 心理领域

时间：2026-11-10T11:45:00+08:00
领域：心理
题目：什么是心医融合？请用一句话说明

## 检查项

- App 版本：2.4.99 / Engine 2.4.1 / Agent V0.10.59
- App 全方位检查：PASS（docs/app_audit_latest.json，fails=[]，warnings=2）
- 全产物库审计：PASS（docs/outputs_audit_latest.json）
  - packed=171 / md=1324 / run_json=447 / verified=48
  - needs_evidence=5 / answer_ready_false=132 / missing_quality=0 / stale_30d=0
  - warnings：packed 无 md 27；md 无 packed 1180；error=9/interrupted=18；重复题 3 组
- 提案 enrich / reassess：PASS（enrich CHANGED 0；reassess 已写 docs/proposals_reassess_latest.json）
- App 系统整体状态：PASS（docs/system_audit_latest.json，fails=[]）
  - warning：_audit_tmp size=602608333B
- 技术知识 triage：PASS（actionable_without_action=0；RAIL Guard 已落地）
- 提案逐条自审：PASS（docs/proposals_self_review_latest.json）
  - 总 pending=55，closed=54，pending=1
  - verdicts：keep_observe=46 / needs_controlled_eval=7 / needs_design_review=1 / human_review=1
  - risks：low=46 / medium=8 / high=1；auto_fix_candidates=0
- 热门话题九领域：已刷新 18 条（15 条 web_fetch 验证 + 3 条 web_search 补齐来源），TTL=21600s
- 安全快照：safe_file_ops snapshot tag=guard-20261110_113155

## 修复项

- 更新 dgtf_memory/hot_topics.json：九领域 18 条，含 question/domain/source/url/fetched/confidence。
- 更新 dgtf_memory/patrol_state.json：下一领域=历史（index 8）。
- 追加 dgtf_memory/patrol_history.jsonl。
- 本轮未修改 App/Agent 关键源码，无版本发布。

## 本轮真跑

- 命令：Meta-DGTF-V2.4.1.py --mode fast --route 0,1,both,all --rounds 1 --max-minutes 2 --max-tokens 90000 --no-self-check
- 状态：rc=0，完成（预算提前收尾）
- 模式：fast / B
- 层/圈：0/1/both/all 各 1 圈
- calls：19
- tokens：86391
- wall：136.2s
- quality：coverage=0.0，answered=0/3，tri_state=[0,0]，tri_quality=unmeasured
- flags：duty_short / no_amp_at_all / all_closure_gaps
- answer_ready：false
- 预算：BUDGET-HARD（已用 86391/76500 tokens）
- 产物：outputs/20261110_114247_什么是心医融合请用一句话说明.packed.json
- 成本窗口：未结算（19 calls / 86391 tokens，未读取计价）

## 验证结果

- App 全方位检查：PASS
- 全产物库审计：PASS
- App 系统整体状态：PASS（fails=[]）
- 技术知识 triage：PASS
- 提案自审：PASS
- 热门话题九领域：已刷新
- 巡检报告门禁：PASS
- 文件完整性：PASS（bad=0）
- App 版本一致性：PASS（2.4.99）

## 待人工确认风险

1. 真跑质量 coverage=0、answered=0/3、answer_ready=false；答案不可作为已验证结论。
2. BUDGET-HARD：86391/76500 tokens；成本窗口未结算，需确认成本可接受性。
3. 55 条提案待逐条人工/受控复核：high=1、medium=8；needs_controlled_eval=7、needs_design_review=1。
4. _audit_tmp 约 602MB，需确认清理策略。
5. outputs 异常 run 状态 error=9/interrupted=18；needs_evidence=5；answer_ready_false=132。
6. App 并发稳定上限、真实 MCP sampling/elicitation 验收仍待人工确认。
7. 工作区存在预置 docs 审计变更，提交前需确认归属。
