# DSH 巡检报告 · 心理领域

时间：2026-11-04T11:18:00+08:00
题目：缓解社交焦虑，AI效果接近人类治疗师，这说明什么？
状态：真实全链路完成，answer_quality=unverified

## 检查项

- App 2.3.2 / Engine 2.3.0 / commit 0c20ff6
- 生产 App 8765：重启后正常
- App 全方位检查：PASS
- App 系统整体状态检查：PASS，fails/warnings/repairs 为空
- 全产物库审计：PASS，packed 262 / md 1184 / run_json 416
- 提案逐条自审：43 条 pending
- 技术知识 triage：PASS，actionable_without_action=0
- 热门话题九领域：已联网核实并更新
- 工作区变更：1 个核心源码未提交修改 + 2 个未跟踪盲测文件
- 巡检轮换状态：心理，下一领域=历史

## 修复项

- App 全方位检查首次失败：GET /api/config 20012ms 超时。
- 已重启现有 8765 App 到 2.3.1，未另起实例；复跑 App 全方位检查 PASS。
- 未修改源码；未触发自动代码修复。
- 热门话题九领域更新 fetched_at / verified_by=web_search。
- 更新 dgtf_memory/patrol_state.json：last_domain=心理，next_domain=历史。
- 追加 dgtf_memory/patrol_history.jsonl。

## 提案逐条自审

- pending：43
- keep_observe：35
- needs_controlled_eval：7
- needs_design_review：1
- 风险：low 35 / medium 7 / high 1
- 自动修复候选：0
- 需人工确认：43

## 本轮真跑

- task id：20261104_110816_20a157
- status：done，exit_code=0
- 问题：缓解社交焦虑，AI效果接近人类治疗师，这说明什么？
- wall：526.4s
- tokens：652907
- calls：99
- quality：coverage 0.5000；answer_quality=unverified；answer_ready=false
- flags：too_many_amp_candidates(83%)
- cost window：¥2.04（start_balance=9.51，end_balance=7.47）
- packed：outputs/20261104_111702_缓解社交焦虑AI效果接近人类治疗师这.packed.json
- 产物 md：20261104_111702_缓解社交焦虑AI效果接近人类治疗师这.md

## 工作区与测试

- 未提交文件：多个（App2.3.2 界面/服务改动、dgtf_engine/dgtf_v2/formal/dgtf_core.py、发布文档等）
- 未跟踪：benchmarks/intent_fidelity_v1/cases_blind_v1.json、docs/blind_v1_one_result.json
- 已核验：
  - scripts/test_dgtf_formal.py：PASS（0 FAIL）
  - scripts/test_intent_adversarial.py：PASS（0 FAIL）
  - scripts/test_intent_fidelity.py：1 FAIL
    - 失败项：IF4-01 用例可匹配产物「水的三态变化有哪些驱动因素」
    - 原因：回退到 V2.3.0 后 outputs 中无对应水三态 packed，属于测试夹具缺失，不是断言逻辑失败
- 未提交上述未完成变更；需人工确认后再提交。

## 验证结果

- App 全方位检查：PASS
- App 系统检查：PASS
- 全产物库审计：PASS，issues=[]
- 技术知识 triage：PASS
- 提案自审：PASS
- 热门话题九领域：已更新
- 巡检报告门禁：PASS（check_patrol_report.py --check）
- 文件完整性：PASS（file_integrity_check.py，bad=0）
- App 版本一致性：PASS（app_version_check.py）
- 完成回执：已写 guard_receipt.json

## 待人工确认风险

1. 1 条 high 风险提案未自动处理，需人工审查。
2. 7 条 needs_controlled_eval 提案需受控评测。
3. 本轮回答 answer_quality=unverified，不能作为已核实事实发布。
4. 工作区存在多个未提交文件（App2.3.2 界面/服务改动、dgtf_core.py、盲测文件、发布文档等）；其中 test_intent_fidelity 因缺少水三态产物失败，需人工决定补跑产物或调整夹具。
5. 回退 V2.3.0 后历史产物中仍有 needs_evidence/unverified 条目，需人工确认是否重跑或标注。
6. 巡检期间存在并发改动：HEAD 从 ca8319c 推进到 0c20ff6，App 从 2.3.1 变为 2.3.2；建议后续巡检前先冻结工作区再复核。
