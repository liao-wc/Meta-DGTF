# DSH 巡检报告 · 历史领域

时间：2026-11-11T00:30:55+08:00
领域：历史
题目：中国在希腊首个联合考古项目取得哪些阶段性进展？

## 检查项

- App 版本：2.10.19 / Engine 2.4.1 / Agent V0.10.59
- App 全方位检查：PASS（docs/app_audit_latest.json，fails=[]）
- 全产物库审计：PASS（docs/outputs_audit_latest.json）
  - packed=172 / md=1326 / run_json=447 / verified=48
  - needs_evidence=5 / answer_ready_false=133 / missing_quality=0 / stale_30d=0
  - warnings：packed 无 md 27；md 无 packed 1181；error=9/interrupted=18；重复题 3 组
- 产物提案渲染：PASS（created=0，skipped=4；enrich CHANGED 0；reassess skipped=61）
- App 系统整体状态：PASS（docs/system_audit_latest.json，fails=[]）
  - warning：_audit_tmp 约 602.7MB
- 技术知识 triage：PASS（actionable_without_action=0；observe=55/already_applied=12/evaluate=8/actionable=1）
- 提案逐条自审：PASS（docs/proposals_self_review_latest.json）
  - pending=57，auto_fix_candidates=0，need_human=57
  - verdicts：keep_observe=49 / needs_controlled_eval=7 / needs_design_review=1
  - risks：low=49 / medium=7 / high=1
- 热门话题九领域：已联网刷新 26 条，覆盖 AI/科技、宇宙、生命/健康、心理、历史、经济、环境、哲学、未来/社会
- 安全快照：safe_file_ops snapshot tag=guard-20261111_002559

## 修复项

- 更新 dgtf_memory/hot_topics.json：九领域来源与时效，保留 question/domain/source/url/fetched/confidence。
- 更新 dgtf_memory/patrol_state.json：本轮领域=历史，下一领域=AI / 科技（index 0）。
- 追加 dgtf_memory/patrol_history.jsonl。
- 写入本轮巡检报告。
- 本轮未修改 App/Agent 关键源码，未做版本发布。

## 本轮真跑

- 命令：Meta-DGTF-V2.4.1.py --mode fast --route 0,1,both,all --rounds 1 --max-minutes 2 --max-tokens 90000 --no-self-check
- 状态：rc=0，完成（预算提前收尾）
- 模式：fast / B
- 层/圈：0/1/both/all 各 1 圈
- calls：21
- tokens：85305
- wall：142.8s
- quality：coverage=0.0，answered=0/5，tri_state=[0,0]，tri_quality=unmeasured
- flags：duty_short / lazy_empty / all_closure_gaps
- answer_ready：false
- 预算：BUDGET-HARD（已用 85305/76500 tokens）
- 产物：outputs/20261111_002922_中国在希腊首个联合考古项目取得哪些阶段性.packed.json
- 成本窗口：未结算（21 calls / 85305 tokens，未读取计价）

## 验证结果

- App 全方位检查：PASS
- 全产物库审计：PASS
- App 系统整体状态：PASS（fails=[]）
- 技术知识 triage：PASS
- 提案自审：PASS
- 热门话题九领域：已刷新
- 巡检报告门禁：PASS
- 文件完整性：PASS（bad=0）
- App 版本一致性：PASS（2.10.19）

## 待人工确认风险

1. 真跑质量 coverage=0、answered=0/5、answer_ready=false；本轮答案不可作为已验证结论。
2. BUDGET-HARD：85305/76500 tokens；成本窗口未结算，需确认成本可接受性。
3. 57 条提案待逐条人工/受控复核：high=1、medium=7；needs_controlled_eval=7、needs_design_review=1。
4. _audit_tmp 约 602.7MB，需确认清理策略。
5. outputs 异常 run 状态 error=9/interrupted=18；needs_evidence=5；answer_ready_false=133。
6. 工作区存在预置 docs 审计变更，提交前需确认归属。
7. App 并发稳定上限、真实 MCP sampling/elicitation 验收仍待人工确认。
