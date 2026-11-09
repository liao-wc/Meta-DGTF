# DSH 巡检报告 · 历史领域（真实全链路完成，质量未达标）

时间：2026-11-09T17:38:54+08:00
题目：北京首次发现隋代长城遗存，对长城史研究意味着什么？
状态：真实全链路完成（engine rc=0），但质量覆盖率为 0，触发 budget stop

## 检查项

- App 2.4.1 / Engine 2.4.1；生产 App 8765 健康 V0.6.9
- App 全方位检查：PASS（rc=0，重跑于清理残留错误日志后）
- 全产物库审计：PASS（rc=0）
- App 系统整体状态检查：PASS（rc=0，fails=[]）
- 提案逐条自审：PASS（61 pending，0 auto-fix；60 human）
- 技术知识 triage：PASS（actionable=1，actionable_without_action=0）
- 热门话题九领域：已联网核实 18 条，TTL 重置为 6h
- 工作区：存在预置审计/产物变更，未整体提交

## 修复项

- _app_err_8765.log 残留 UnicodeDecodeError Traceback，导致 App 全量检查首次失败。
  - 已备份到 _audit_tmp/stale_app_err_8765_20261109.log，清空错误日志后重跑 PASS。
- 技术 actionable（CADF 上下文剪枝）已写入提案：prop-manual-0ea2d26a5c。
- 更新 dgtf_memory/hot_topics.json 九领域 18 条，来源/URL/时效/置信度齐全。
- 更新 patrol_state.json 与 patrol_history.jsonl：下一领域=经济（index 5）。

## 本轮真跑

- task/run id：20261109_173628 / 20261109_173752
- 问题：北京首次发现隋代长城遗存，对长城史研究意味着什么？
- 状态：done（engine rc=0）
- 模式：fast / B；route 0,1,both,all；各 1 圈
- calls：26
- tokens：107020
- wall：约 146s（17:36:28–17:38:54）
- quality：coverage=0.0，answered=0/4，tri_alpha=-0.324（不可靠），flags=position_all_same_structural, all_closure_gaps
- answer_quality：needs_evidence（最终答案被答案门降级/为空）
- budget：已用 107020 >= 阈值 102000，触发 BUDGET-HARD
- packed：outputs/20261109_173752_北京首次发现隋代长城遗存对长城史研究意.packed.json
- cost window：未结算（DeepSeek 26 calls / 107020 tokens；未读取计价）

## 验证结果

- App 全方位检查：PASS
- App 系统检查：PASS
- 全产物库审计：PASS
- 提案自审：PASS
- 技术知识 triage：PASS
- 热门话题九领域：已更新
- 巡检报告门禁：PASS（CHECK PASS）
- 文件完整性：PASS（bad=0）
- App 版本一致性：PASS（2.4.1）
- 完成回执：PASS（guard-20261109_173153）

## 待人工确认风险

1. 真跑质量覆盖率为 0，答案门降级，不能作为已验证答案；需要换更短问题/提高预算/重跑历史领域。
2. 触发 BUDGET-HARD（107020/102000 tokens），成本窗口未结算，需人工确认是否可接受。
3. 61 条提案待人工：high=1、medium=8、low=52；其中 7 条 needs_controlled_eval。
4. _audit_tmp 约 602MB（含 release/adapter/gsm8k 等审计缓存），未删除，需人工确认清理策略。
5. 工作区存在预置 docs 审计修改/删除与本次巡检变更，提交前需确认归属。
6. 热门话题来源已联网核实，但未逐条 web_fetch 全文；时效与置信度需人工抽查。

## 下一步

- 轮换下一领域：经济（index 5）。
- 优先复核 needs_evidence 与 answer_ready=false 的产物，不直接改分类。
- 对 CADF 上下文剪枝提案做受控 A/B（默认关闭，质量不降再开）。
