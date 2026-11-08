# 道生三阶 · 主张账本（Claims Ledger）

> 目的：区分“已实现机制”“已验证效果”“仍属思辨”，避免把工程完整误认为道已抵达。
> 规则：没有操作化定义与证据的，只能标 speculative；工程门禁通过只能标 mechanism。

| ID | 主张 | 操作化定义 | 当前证据 | 状态 |
|---|---|---|---|---|
| C1 | 四层契约存在且可执行 | 0/1/both/all 产物契约字段与越权拒绝 | 架构文档、V2.3.0 产物、DGTF-Core v1 | mechanism |
| C2 | 0/1/&/all 的过程红线可检查 | I0–I5 不变量在真实产物上 0 违规 | docs/dgtf_fidelity_30.json（30/30） | mechanism |
| C3 | 合法弃权可作为一等结果 | legitimate_abstention 指标 | 30 份中 19 份识别为合法弃权 | mechanism |
| C4 | 模型能解释宇宙生成 | 可检验预测/回测 | 无 | speculative |
| C5 | 模型能解释文明演化 | 文明动力学回测 | 无 | speculative |
| C6 | 模型能解释创造本质 | 盲评新颖×有用 | 无外部盲评 | speculative |
| C7 | 命运可预测 | 预注册预测校准 | 无 | speculative |
| C8 | “道”就是调度/Pareto | — | 只是功能类比 | metaphor（不是验证对象） |
| C9 | `(all)` 是全息整合 | 整体性/不重写/全层可追 | 目前只验证到闭合字段 | partial |
| C10 | 形式语义完整 | 可执行不变量+过程基准 | v1 仅安全不变量 | partial |
| C11 | IntentBench 能回归过程保真 | 主集 12 + holdout 10 + 盲测 4 + 对抗 6 | docs/intent_fidelity_v1.json、intent_fidelity_holdout_v1.json、blind_v1_results.json；负向 6/6 判红 | mechanism |
| C12 | IntentBench 已外部盲评/语义验证 | 外部盲评+语义 rubric | docs/blind_review_v1/README.md（包 8 条；cloud proxy 2.52 + 独立 AI 2.50，均非人类外部） | partial |

## 使用约定

1. 发布报告必须列出状态为 speculative/partial 的条目；
2. 不允许把 mechanism 写成 validated；
3. 每次提升状态必须引用可复现证据路径；
4. C4–C7 若要推进，必须另立预注册实验，不能用户评审替代。
| C13 | 保真门禁可执行 | trace+主集+holdout+盲测证据 一键检查 | docs/fidelity_gate_latest.json（142/142 + blind 21/21） | mechanism |
| C14 | 预注册盲题可运行 | 新问题+运行前写定期望 | docs/blind_v1_results.json（4/4）；仍非外部盲评 | mechanism |
| C15 | 外部盲评包可导出 | 匿名样本+rubric+评分模板 | docs/blind_review_v1/review_sheet.jsonl（8 条） | mechanism |
| C16 | 过程保真与语义质量可分离 | 同批样本的过程分与语义 proxy 分 | docs/blind_review_v1/scores_summary_cloud_groups.json（盲测 1.33 / 生产 3.71）、blind_cloud_contrast_20261104.json（BL-03 local 1 vs cloud 3） | mechanism |
| C17 | 提高 effort/rounds 可让 BL-03 ready | 同题 effort/rounds 对照 | docs/blind_budget_study_20261104.md（仍 false，成本更高） | refuted |
| C18 | answer_quality=verified 就代表 ready | 全量产物审计 | docs/truncation_audit_latest.json（37 份 verified 但未 ready；停因预算截断） | refuted |
| C19 | verified 未 ready 必须说明原因 | I6 不变量 | docs/formal/道生三阶-形式语义与不变量_v1.md；dgtf_fidelity_30.json；truncation_audit_latest.json（新产物 30/30 PASS） | mechanism |
| C20 | 历史 verified-not-ready 都满足 I6 | 37 份历史截断审计 | docs/truncation_audit_latest.json（26/37 FAIL，原因是空） | refuted |
| C21 | 历史 I6 缺口被隔离且不进入最近窗口 | I6 隔离清单 + 最近 30 窗口检查 | docs/i6_quarantine_latest.json（26 条；最近 30 无交集） | mechanism |
| C22 | rounds=2 可让 BL-03 ready | rounds=2 逐层复核 | docs/blind_budget_study_20261104.md（仍 false；all 层仍截断） | refuted |
| C23 | 结构饱和度被推迟是自然停缺失的主因 | 36 份停止判据审计 | docs/stop_criteria_audit_20261104.md；stop_criteria_audit_latest.json | mechanism |
| C24 | 范围感知可安全自然停 | 两种离线启发式交叉复核 | docs/stop_scope_analysis_20261104.md（bigram 27/36 vs jieba 3/36，差异过大，不可执行） | refuted |
| C25 | DGTF 宪章/本体映射可加载 | 只读 charter + ontology 报告 + 自测 | docs/ontology/README.md；docs/ontology/latest.json；DGTF-Core trace.ontology | mechanism |
| C26 | 三种 traversal policy 已进入引擎 | descend/ascend/dialectic 实跑 | docs/ontology/latest.json（全部 legacy_common） | refuted |
| C27 | 道审已制度化并可否决语义决策 | 可否决过早 all/压平张力 | docs/dao_audit/dao_audit_latest.json（v0 只硬否结构违规，语义仍 pending） | partial |
| C28 | 道审 v0 可硬否结构违规 | dao_score/charter 不一致必须 VETO | docs/dao_audit/dao_audit_latest.json；scripts/test_dao_audit.py | mechanism |
| C29 | 三种 traversal 可 shadow 规划 | 规则选择 + 层序计划 + executed=false | docs/ontology/latest.json；scripts/test_ontology.py | mechanism |
| C30 | 三种 traversal 已实际执行 | 引擎层序切换/AB | docs/ontology/latest.json（executed=false） | refuted |
| C31 | 道审否决可登记/解除并命中最近产物 | veto registry + 自测 | docs/dao_audit/README.md；scripts/test_dao_audit.py | mechanism |
| C32 | 改 route 顺序即可执行 descend | --route 1,0,both,all 实测 | docs/traversal_execution_test_20261104.json（dispatch 仍 0,1,both,all） | refuted |
| C33 | 原初问题已转成可证伪议程结构 | 假设/观测/预测/反例/最小实验五字段校验 | docs/research/README.md；agenda_latest.json（4 条全部 not_started） | mechanism |
| C34 | 负能力指标已 shadow 记录 | zero/tension/integration/generativity 读数 | docs/ontology/README.md；docs/ontology/latest.json | mechanism |
| C35 | 道审可检测过早 all/张力压平 | 语义告警 + 合成测试 | docs/dao_audit/README.md；scripts/test_dao_audit.py | mechanism |
| C36 | 语义告警可自动否决 | 自动语义 veto | docs/dao_audit/dao_audit_latest.json（semantic_veto_ready 仅标记） | refuted |
| C37 | traversal 已有 pass 级可测试设计 | ascend/descend/dialectic pass 计划 + 未支持标记 | dgtf_engine/dgtf_v2/traversal_plan.py；scripts/test_traversal_plan.py | mechanism |
| C38 | 引擎已执行 descend/dialectic | 引擎 pass 调度 | docs/ontology/traversal_engine_design_v1.md（engine_supported=false） | refuted |
| C39 | App→本地/云/引擎→pack→ontology→trace→道审→议程全链路可离线串通 | 9 stage 全链路审计 | docs/fullchain_audit_20261104.md；docs/fullchain_latest.json | mechanism |
| C40 | 可按状态选择 0/1/both/all 并区分执行前提 | 选层纯函数 + 事实/冲突/决策/边界测试 | docs/ontology/state_driven_layers_v1.md；scripts/test_state_selector.py | mechanism |
| C41 | 引擎/App 已按状态选层执行 | 默认 route 已改 + A/B | docs/ontology/state_driven_layers_v1.md（App 已有 route_policy=state opt-in；默认未改） | partial |
| C42 | 道审已进入自反馈/EML 并改变行为 | feedback/EML 候选 + 行为 A/B | dgtf_engine/dgtf_v2/dao_feedback.py（候选已接入；行为 A/B 未做） | partial |
| C43 | 本地模型已明确为辅助、不抢主力 | 默认主路径/本地质量对照 | docs/目标重理解_v2.md（目标；默认云，但本地 profile 仍可抢跑，partial） | partial |
| C44 | App plan 可按状态选层（opt-in） | state_selection + route_policy=state | docs/ontology/state_driven_layers_v1.md；daosheng_mode.build_plan | mechanism |
| C45 | 道审信号进入 EML 候选生成 | dao_feedback + self_feedback 集成 | scripts/test_dao_feedback.py；dgtf_engine/dgtf_v2/dao_feedback.py | mechanism |
| C46 | 道审候选应用后产生可测的下一次运行差异 | 确定性 EML 应用模拟 | docs/dao_eml_ab_latest.json（all+1/both+1/思考环节） | mechanism |
| C47 | 状态选层可做离线路线审计 | 最近 20 份实际/选中/跳过层 | docs/ontology/state_route_ab_20261104.md；docs/state_route_ab_latest.json | mechanism |
| C48 | 状态选层省层不降质 | 在线同题 A/B | docs/ontology/state_route_ab_20261104.md（仅事后审计，10 跳过/0 风险行） | refuted |
| C49 | 三公式作为默认入口路线被保留 | LayerScheduler.entry_route + policy 测试 | dgtf_engine/dgtf_v2/layer_state_machine.py；scripts/test_layer_state_machine_policy.py | mechanism |
| C50 | 引擎调度层已接入实时层状态机（shadow） | 运行中 before/after layer 决策记录 | dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.3.1.py；dgtf_engine/dgtf_v2/layer_state_machine.py | mechanism |
| C51 | 实时状态机默认强制选层 | DGTF_LAYER_SCHEDULER=on 默认 | docs/ontology/state_driven_layers_v1.md（默认 shadow，enforce=off） | refuted |
| C52 | 状态机可零成本 runtime replay | 20 份产物/80 entry 重放 | docs/ontology/layer_scheduler_replay_20261104.md；docs/layer_scheduler_replay_latest.json | mechanism |
| C53 | v0 状态机 runtime 已实际省层 | 真实 dispatch 跳层 | docs/ontology/layer_scheduler_real_20261104.md（planned skip both/all，但 dispatch 全跑） | refuted |
| C54 | qtype-aware replay 可 skip 19 且 risk=0 | 20 份/80 entry 重放 | docs/layer_scheduler_replay_latest.json | mechanism |
| C55 | 引擎真实运行可写出 layer_scheduler trace | 本地真跑 pack | docs/ontology/layer_scheduler_real_20261104.md；docs/layer_scheduler_real_20261104.json | mechanism |
| C56 | 运行时状态机已按状态实际跳过层 | dispatch 少层 | docs/layer_scheduler_real_20261104.json（dispatch=0,1,both,all，shadow） | refuted |
| C57 | 可零成本审计 enforce 的结构损失 | shadow pack 裁剪模拟 | docs/ontology/layer_scheduler_enforce_loss_20261104.md；docs/layer_scheduler_enforce_loss_latest.json | mechanism |
| C58 | enforce 省层是安全/质量中性的 | 真实质量 A/B | docs/layer_scheduler_enforce_loss_latest.json（丢 both threads/duels、all decision；quality 未测） | refuted |
| C59 | 保护规则可阻止丢张力/决策的跳过 | view dict 修复 + tension 保护 | dgtf_engine/dgtf_v2/layer_state_machine.py；docs/ontology/layer_scheduler_protected_20261104.md | mechanism |
| C60 | 保护规则下仍能省层 | replay planned_skips | docs/ontology/layer_scheduler_protected_20261104.md（0/80） | refuted |
| C61 | 本体/侧车/App 可观测层调度 | build_report + fidelity + UI | scripts/test_ontology_scheduler.py；dgtf_engine/dgtf_v2/ontology.py；dgtf_app/server.py；dgtf_app/static/app.js | mechanism |
| C62 | skip guard 可从 shadow 误跳过中学习并影响后续计划 | finalize + guard 单测 | scripts/test_layer_scheduler_guard.py；dgtf_engine/dgtf_v2/layer_state_machine.py | mechanism |
| C63 | 当前 replay 已触发 guard 学习 | guard 非空 | docs/layer_scheduler_replay_latest.json（guard={}；protected 规则 0 skip） | refuted |
| C64 | guard 学习闭环可把误跳过转成未来不跳过 | relaxed replay + finalize + guard | docs/ontology/layer_scheduler_guard_replay_20261104.md；docs/layer_scheduler_guard_replay_latest.json | mechanism |
| C65 | guard 学习已在生产默认规则下触发 | 生产 replay guard 非空 | docs/layer_scheduler_replay_latest.json（guard={}；protected 0 skip） | refuted |
| C66 | guard survey 可统计不可跳层 | 20 outputs + 1 targeted real | docs/ontology/layer_scheduler_guard_survey_20261104.md；docs/layer_scheduler_guard_survey_latest.json | mechanism |
| C67 | 当前产物中存在可安全跳过的层 | guard survey planned skips | docs/layer_scheduler_guard_survey_latest.json（0/20 outputs；唯一触发被 guard 标不可跳） | refuted |
| C68 | 可从 packed 分类语义 0/&/决策状态 | state_signals + ontology + App | scripts/test_state_signals.py；dgtf_engine/dgtf_v2/state_signals.py | mechanism |
| C69 | 语义状态可直接支持安全 skip | strict A/B | docs/ontology/state_driven_layers_v1.md（仅读数，未作为 skip 依据） | refuted |
| C70 | 状态机不只 skip，还能 add 缺失层 | after_layer 产出 add + 单测 | scripts/test_layer_scheduler_add.py；dgtf_engine/dgtf_v2/layer_state_machine.py | mechanism |
| C71 | enforce 已真实按状态增加层 | 真实 dispatch 增加层 | docs/ontology/layer_scheduler_add_real_20261104.md（真实 views=0,1,both,all） | mechanism |
| C72 | add 层依赖顺序可零成本审计 | 模拟 add both/all | docs/ontology/layer_scheduler_add_audit_20261104.md；docs/layer_scheduler_add_audit_latest.json | mechanism |
| C73 | add 层的 rounds/成本已校准 | rounds=1 占位 | docs/layer_scheduler_add_audit_latest.json（rounds_default=1，未估成本） | refuted |
| C74 | add 层可提升质量 | add 前后真实质量 A/B | docs/ontology/layer_scheduler_add_real_20261104.md（answer_ready=false，bad_json=16） | refuted |
| C75 | 本地 2048 prompt + 1024 max 不再因 graph cache 503 | graph max_new 收口 | docs/local_graph_cap_fix_20261104.md | mechanism |
| C76 | graph 长度修复提升本地答案质量 | 同题质量 A/B | docs/local_graph_cap_fix_20261104.md（只修 503，质量未测） | refuted |
| C77 | 三 policy 入口/终点契约可执行审计 | contract + should_stop | docs/ontology/traversal_goal_20261104.md；scripts/test_traversal_goal.py | mechanism |
| C78 | 引擎默认 dispatch 已按 formula 起点/终点执行 | 真实 dispatch 顺序 | docs/ontology/traversal_goal_20261104.md（默认仍 0 起；仅 enforce 终点 break） | refuted |
| C79 | 三 policy 起点可重排 dispatch | start_order + enforce 队列 | scripts/test_traversal_start_order.py；dgtf_engine/dgtf_v2/traversal_goal.py | mechanism |
| C80 | 默认（shadow）已按 formula 起点执行 | 默认 dispatch 顺序 | docs/ontology/traversal_goal_20261104.md（仅 enforce 重排） | refuted |
| C81 | 三 policy 起点/层依赖可零成本审计 | start/order/deps | docs/ontology/traversal_start_audit_20261104.md；docs/traversal_start_audit_latest.json | mechanism |
| C82 | 引擎 1 先跑不依赖 0 层实现 | descend 真实运行 | docs/layer_scheduler_descend_real_20261104.json（1→0 成功；质量 unverified） | mechanism |
| C83 | 中间过程可跳 policy 且终点不变 | jump_policy + 单测 | scripts/test_traversal_policy_jump.py；dgtf_engine/dgtf_v2/layer_state_machine.py | mechanism |
| C84 | 引擎已自动按状态跳 policy | 真实 policy jump | docs/ontology/traversal_descend_real_20261104.md（仅 API，无自动规则） | refuted |
| C85 | dialectic 自动 policy 跳转 API | auto_jump + 单测 | scripts/test_traversal_auto_jump.py；dgtf_engine/dgtf_v2/layer_state_machine.py | mechanism |
| C86 | 引擎已自动执行 policy 跳转后的层 | 真实 policy jump dispatch | docs/ontology/traversal_ascend_real_20261104.md（只记录） | refuted |
| C87 | ascend 真实 0→1 并到终点停 | 本地 enforce | docs/layer_scheduler_ascend_real_20261104.json | mechanism |
| C88 | dialectic 真实起点→all 并中途 policy 跳 | 本地 enforce | docs/layer_scheduler_dialectic_real_20261104.json | mechanism |
| C89 | dialectic 真实跑质量/成本已优化 | 质量 A/B + token 对照 | docs/layer_scheduler_dialectic_real_20261104.json（unverified，216906 tokens） | refuted |
| C90 | 终点层不会被 skip 规则跳过 | end protection 单测 | scripts/test_traversal_end_protection.py | mechanism |
| C91 | 本体/App 可观测 policy 起点/终点/path | ontology + App | scripts/test_ontology_scheduler_goal.py；dgtf_engine/dgtf_v2/ontology.py；dgtf_app/server.py | mechanism |
| C92 | 0/1/both/all 独立保真可审计 | 逐层 view+contract | docs/ontology/traversal_layer_fidelity_20261104.md；docs/traversal_layer_fidelity_latest.json | mechanism |
| C93 | 所有真实 pack 都四层独立保真 | current packs | docs/traversal_layer_fidelity_latest.json（known_bad=1 旧 dialectic 跑） | refuted |
| C94 | 本体/App 可观测逐层独立保真 | layer_fidelity + fidelity/UI | scripts/test_ontology_layer_fidelity.py；dgtf_engine/dgtf_v2/ontology.py；dgtf_app/server.py | mechanism |
| C95 | add 有上限且 blocked 不会进入 dispatch | max_added + 单测 | scripts/test_layer_scheduler_max_added.py；docs/ontology/layer_scheduler_max_added_20261104.md | mechanism |
| C96 | fullchain 覆盖三 traversal policy 起终点证据 | fullchain stage | scripts/fullchain_audit.py；docs/fullchain_latest.json | mechanism |
| C97 | 三 policy 可做过程读数对比 | 真实 pack 过程表 | docs/ontology/traversal_policy_ab_20261104.md；docs/traversal_policy_ab_latest.json | mechanism |
| C98 | 三 policy 已有同题质量 A/B | 同题对照 | docs/ontology/traversal_policy_ab_20261104.md（不同问题，不能比质量） | refuted |
| C99 | 0 可区分为 no_answer/off_target/evidence_gap/honest_unknown/process_cut | state_signals 分类 | scripts/test_zero_categories.py；dgtf_engine/dgtf_v2/state_signals.py | mechanism |
| C100 | 三 policy 已有同题真实过程/成本 A/B | 同题本地真跑 | docs/ontology/traversal_policy_same_question_ab_20261104.md；docs/traversal_policy_same_question_ab_latest.json | mechanism |
| C101 | 同题 A/B 已证明三 policy 质量差异 | 同题质量对照 | docs/traversal_policy_same_question_ab_latest.json（全 unverified，质量不可比） | refuted |
| C102 | 本体/App 可观测 tokens/calls/每层成本 | build_report cost + UI | scripts/test_ontology_cost.py；dgtf_engine/dgtf_v2/ontology.py | mechanism |
| C103 | 可按题面给出 policy 建议并进 plan | select_policy + plan 字段 | scripts/test_traversal_policy_select.py；dgtf_app/daosheng_mode.py | mechanism |
| C104 | 引擎/App 已自动按建议切换 policy | 默认执行 | docs/ontology/state_driven_layers_v1.md（仅建议，不自动） | refuted |
| C105 | 引擎默认用 policy 建议（shadow）且可观测来源 | select_policy + policy_source + 真实 shadow | docs/layer_scheduler_auto_suggest_real_20261104.json；scripts/test_layer_scheduler_auto_source.py | mechanism |
| C106 | 引擎已自动切换并执行 policy 建议 | enforce 下 auto_suggest | docs/layer_scheduler_auto_enforce_real_20261104.json（descend 1→0；默认仍 shadow） | mechanism |
| C107 | policy 建议可估算层子集成本 | 20 份路由审计 | docs/ontology/traversal_policy_route_audit_20261104.md；docs/traversal_policy_route_audit_latest.json | mechanism |
| C108 | 按建议路由可省成本且质量不降 | 同题执行 A/B | docs/ontology/traversal_route_saving_ab_20261104.md（省成本成立；质量不降未证） | refuted |
| C109 | 同题建议 ascend 路由比全 dialectic 省 60% tokens | 同题真跑对比 | docs/ontology/traversal_route_saving_ab_20261104.md；docs/traversal_route_saving_ab_latest.json | mechanism |
| C110 | 建议路由与全 dialectic 过程读数相同 | 过程对比 | docs/traversal_route_saving_ab_latest.json（closure vs reconstruction；falsifiability false vs true） | refuted |
| C111 | 三 policy 真实证据与宪章契约一致 | 4 份证据 start/end/终点点审计 | docs/ontology/traversal_contract_audit_20261104.md；docs/traversal_contract_audit_latest.json | mechanism |
| C112 | 三 policy 已完成匿名独立 AI 盲评 | blind reviewer | docs/ontology/policy_blind_review_v1_20261104.md；docs/blind_policy_v1/scores_reviewer.json | mechanism |
| C113 | dialectic 语义质量优于 descend/ascend | 匿名盲评 | docs/blind_policy_v1/scores_reviewer.json（overall A=2,B=1,C=2；无 dialectic 优势） | refuted |
| C114 | 可自动检测答案模板泄漏与部分矛盾 | 启发式审计 | docs/ontology/answer_integrity_audit_20261104.md；docs/answer_integrity_audit_latest.json | mechanism |
| C115 | 三份同题答案完整、无模板泄漏 | 完整性审计 | docs/answer_integrity_audit_latest.json（3/3 含模板标记；clean_n=0） | refuted |
| C116 | 本体可检测答案模板泄漏与危险成功标记 | answer_hygiene | scripts/test_answer_hygiene.py；dgtf_engine/dgtf_v2/answer_hygiene.py | mechanism |
| C117 | 真实答案已无模板泄漏 | 真实 pack 扫描 | docs/ontology/answer_hygiene_20261104.md（dialectic 仍有 WEB-NEED） | refuted |
| C118 | 引擎卫生门可把模板泄漏答案压成非 ready | 卫生门 + 扫描单测 | docs/ontology/answer_hygiene_gate_20261104.md；dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.3.1.py | mechanism |
| C119 | 已观察到卫生门实际拦下一次本可 ready 的答案 | 真实反例 | docs/ontology/answer_hygiene_gate_20261104.md（无样本） | refuted |
| C120 | 卫生门能拦下“本可 ready + 模板”的合成样本 | guard 单测 | scripts/test_answer_hygiene_guard.py；docs/ontology/answer_hygiene_guard_20261104.md | mechanism |
| C121 | 引擎可剥离最终 md 的 WEB-NEED 协议标记 | strip_template_leaks | scripts/test_answer_hygiene_strip.py；docs/template_strip_preview_latest.json | mechanism |
| C122 | 模板泄漏已全部清理 | 清理预览 | docs/template_strip_preview_latest.json（仅 WEB-NEED 消失；clean 仍 false） | refuted |
| C123 | 卫生扫描只把 WEB-NEED 当泄漏，不误伤显化说明/技术词 | markers 收窄 | scripts/test_answer_hygiene_markers.py；docs/ontology/answer_hygiene_markers_20261104.md | mechanism |
| C124 | 原宽标记集对真实答案无误报 | 误报复查 | docs/ontology/answer_hygiene_markers_20261104.md（显化说明/模板被误报） | refuted |
| C125 | 可检测答案中 clean=True 与缺口/closure_gap 的矛盾 | 矛盾审计 | scripts/test_answer_integrity_contradictions.py；docs/answer_integrity_audit_latest.json | mechanism |
| C126 | 三份同题答案内部无自相矛盾 | 矛盾审计 | docs/answer_integrity_audit_latest.json（A/B/C 均命中） | refuted |
| C127 | 卫生门可检测矛盾并阻断 ready | 卫生 guard + 矛盾模式 | scripts/test_answer_hygiene_contradictions.py；docs/ontology/answer_hygiene_contradictions_20261104.md | mechanism |
| C128 | 过程 clean 口径明确化可减少 clean-vs-gap 误判 | 文本口径 + 预览 | scripts/test_clean_label.py；docs/clean_label_preview_latest.json | mechanism |
| C129 | 改 clean 口径即修复语义矛盾 | 语义复查 | docs/clean_label_preview_latest.json（4/4 vs 缺口仍在） | refuted |
| C130 | 过程层达标口径明确化可消除 4/4-vs-gap 误判 | 文本口径 + 测试 | scripts/test_layer_label.py；docs/ontology/layer_label_20261104.md | mechanism |
| C131 | 改达标层口径即修复缺口语义 | 语义复查 | docs/ontology/layer_label_20261104.md（缺口事实未修） | refuted |
| C132 | 新口径真实产物已无 clean=True/达标层 4/4 矛盾 | 同题 ascend 重跑 | docs/after_label_fix_real_latest.json；scripts/test_after_label_fix.py | mechanism |
| C133 | 新口径产物已完全干净 | 真实 md 扫描 | docs/after_label_fix_real_latest.json（仍有“所有行动”） | refuted |
| C134 | “所有行动”不应作为卫生泄漏标记 | 误报复查 | docs/ontology/remove_all_actions_false_positive_20261104.md；scripts/test_after_label_fix.py | mechanism |
| C135 | 卫生检测 clean 等于答案可用 | 语义复查 | docs/after_label_fix_real_latest.json（ready=false, unverified） | refuted |
| C136 | 引擎残余 clean 标签已全部改为过程口径 | 源码测试 | scripts/test_engine_clean_labels.py；docs/ontology/dialectic_residual_20261104.md | mechanism |
| C137 | 当前 dialectic 真实产物已无 clean=True | 补丁后 dialectic 真跑 | docs/after_residual_dialectic_real_latest.json；scripts/test_after_residual_dialectic.py | mechanism |
| C138 | 卫生检测 clean 等于 dialectic 答案可用 | 补丁后真跑 | docs/after_residual_dialectic_real_latest.json（ready=false, unverified） | refuted |
| C139 | 三 policy 已完成第二轮匿名独立 AI 盲评 | blind v2 | docs/ontology/policy_blind_review_v2_20261104.md；docs/blind_policy_v2/scores_reviewer.json | mechanism |
| C140 | 标签/卫生修复提升了盲评语义分 | blind v1 vs v2 | docs/blind_policy_v2/scores_reviewer.json（overall A=2,B=2,C=2） | refuted |
| C141 | 显化说明 route 优先显示实走顺序 | route display fix | scripts/test_route_display.py；docs/ontology/route_display_20261104.md | mechanism |
| C142 | 旧 descend 产物的 route 显示已一致 | 真实旧产物 | docs/ontology/route_display_20261104.md（旧产物未重写） | refuted |
| C143 | 无行动时不再宣称所有行动都有回退 | 空行动分支 | scripts/test_no_actions_fallback_text.py；docs/ontology/empty_actions_fallback_20261104.md | mechanism |
| C144 | 旧 B 产物没有“无行动却称有回退” | 旧产物复查 | docs/ontology/empty_actions_fallback_20261104.md（旧产物未重写） | refuted |
| C145 | route 实走顺序与空行动回退句修正在真实产物中生效 | descend 真跑 | docs/descend_after_routefix_latest.json；scripts/test_descend_after_routefix.py | mechanism |
| C146 | md 有显式“答案性内容”区，无答案时明确说明 | answer section | scripts/test_answer_section.py；scripts/test_answer_section_real.py；docs/answer_section_real_latest.json | mechanism |
| C147 | 加答案性内容区提升了答案语义质量 | 真跑复查 | docs/answer_section_real_latest.json（ready=false, unverified） | refuted |
| C148 | 本体/App 可观测 answer_available | answer_available | scripts/test_answer_available.py；docs/ontology/answer_available_20261104.md | mechanism |
| C149 | answer_available 与真实空答案一致 | 5 份真实产物 | docs/answer_available_real_latest.json；scripts/test_answer_available_real.py | mechanism |
| C150 | 三 policy 真实跑已产出答案文本 | 真实产物 | docs/answer_available_real_latest.json（5/5 空答案） | refuted |
| C151 | 本地 8773 可生成自由答案文本 | 直接 prompt 探测 | docs/local_answer_probe_latest.json（返回任务 JSON） | refuted |
| C152 | 空答案主因是本地模型协议/能力边界 | 本地探测 + 空答案证据 | docs/ontology/local_answer_probe_20261104.md；docs/answer_available_real_latest.json | mechanism |
| C153 | App plan 明确声明答案能力 process_only/cloud_available | answer_capability | scripts/test_answer_capability.py；docs/ontology/answer_capability_plan_20261104.md | mechanism |
| C154 | process_only 声明能阻止空答案 | 真跑复查 | docs/ontology/answer_capability_plan_20261104.md（只是声明） | refuted |
| C155 | App plan 会读 .env 判断云 key，而不只看进程 env | dotenv 检测 | scripts/test_answer_capability.py | mechanism |
| C156 | 只用进程 env 判定“无云 key”是正确的 | 环境复查 | docs/ontology/answer_capability_plan_20261104.md（.env 中有 DGTF_API_KEY） | refuted |
| C157 | 云 API 真跑可产出答案文本 | 真云 dialectic | docs/cloud_dialectic_full_latest.json；scripts/test_cloud_dialectic_full.py | mechanism |
| C158 | 云 dialectic 可达 all 终点 | 云完整+续跑 | docs/cloud_dialectic_resume2_latest.json（views 全四层，reached_end=true） | mechanism |
| C159 | 云答案 ready | 真云完整 dialectic | docs/cloud_dialectic_final_latest.json（verified, ready=true） | mechanism |
| C160 | 云答案可达 verified | 真云续跑 | docs/cloud_dialectic_resume2_latest.json（quality=verified） | mechanism |
| C161 | CLI 支持 resume_ckpt 续跑已完成层 | --resume-ckpt | scripts/test_resume_ckpt_cli.py；docs/ontology/resume_ckpt_cli_20261105.md | mechanism |
| C162 | 续跑预算低于快照累计消耗仍可继续 | 云续跑实验 | docs/ontology/resume_ckpt_cli_20261105.md（立即 token 预算到点） | refuted |
| C163 | 云 dialectic 可四层到 all 且 verified+ready=true | 真云完整跑 | docs/cloud_dialectic_final_latest.json；scripts/test_cloud_dialectic_final.py | mechanism |
| C164 | 云 dialectic 成本可忽略 | 成本读数 | docs/cloud_dialectic_final_latest.json（146 calls / 1,197,680 tokens） | refuted |
| C165 | 云 ready 答案通过独立语义盲评 | 独立 blind review | docs/blind_cloud_final/scores_reviewer.json（overall 2, directness 1） | refuted |
| C166 | answer_ready=true 意味着正面回答原问题 | 盲评 + 账本自陈 | docs/ontology/cloud_ready_blind_review_20261105.md | refuted |
| C167 | answer_hygiene 能拦住自陈换题/伪合 | self_defeat guard | scripts/test_self_defeat_guard_real.py；docs/self_defeat_guard_latest.json | mechanism |
| C168 | 账本候选答案能提升盲评直接性 | 二次盲评 | docs/blind_cloud_candidates/scores_reviewer.json（directness 1→2） | mechanism |
| C169 | 账本候选答案能让 overall 通过 | 二次盲评 | docs/blind_cloud_candidates/scores_reviewer.json（overall 仍 2） | refuted |
| C170 | 候选答案与元层最终结论一致 | 盲评引文 | docs/blind_cloud_candidates/scores_reviewer.json（签字位置 vs 产量问题） | refuted |
| C171 | 引擎能检出候选答案与元层结论冲突并拒 ready | conflict guard | scripts/test_answer_candidate_conflicts_real.py；docs/candidate_conflicts_latest.json | mechanism |
| C172 | 云账本候选答案彼此/与元层一致 | 真实云账本 | docs/candidate_conflicts_latest.json（签字位置 vs 产量问题） | refuted |
| C173 | 冲突后暂定结论能提升 substance/falsifiability/tension | 第三次盲评 | docs/blind_cloud_resolution/scores_reviewer.json（2→3,2→3,3→4） | mechanism |
| C174 | 冲突后暂定结论能让 overall 通过 | 第三次盲评 | docs/blind_cloud_resolution/scores_reviewer.json（overall 仍 2） | refuted |
| C175 | 暂定结论可离开账本独立理解 | 第三次盲评 | docs/blind_cloud_resolution/scores_reviewer.json（「产量问题」离开账本不可解释） | refuted |
| C176 | 外部综合能把 directness 提到 3 | 第四次盲评 | docs/blind_standalone/scores_reviewer.json（directness 2→3） | mechanism |
| C177 | “不是时间/位置，所以是产量”是穷尽划分 | 第四次盲评 | docs/blind_standalone/scores_reviewer.json（伪三难推理） | refuted |
| C178 | “产量”在答案中有定义 | 第四次盲评 | docs/blind_standalone/scores_reviewer.json（全篇无定义） | refuted |
| C179 | 正面「入口签发」综合可达 overall 3 | 第五次盲评 | docs/blind_standalone_v2/scores_reviewer.json（overall 3, directness 4） | mechanism |
| C180 | 「签字/收据」隐喻已被定义清楚 | 第五次盲评 | docs/blind_standalone_v2/scores_reviewer.json（未定义隐喻） | refuted |
| C181 | 外部综合 alone 足以发版 | 第五次盲评 | docs/blind_standalone_v2/scores_reviewer.json（overall 3 但命题未说清） | refuted |
| C182 | 显式定义+补桥能保住 overall 3 | 第六次盲评 | docs/blind_standalone_v3/scores_reviewer.json（overall 3） | mechanism |
| C183 | 定义即解释（定义复述足以说明关系） | 第六次盲评 | docs/blind_standalone_v3/scores_reviewer.json（以定义代替论证） | refuted |
| C184 | 「秩序=记录系统」已获论证 | 第六次盲评 | docs/blind_standalone_v3/scores_reviewer.json（未加说明的等同） | refuted |
| C185 | 「创造」「秩序」已被定义 | 第六次盲评 | docs/blind_standalone_v3/scores_reviewer.json（本身未定义） | refuted |
| C186 | v4 综合可达 overall 4 | 第七次盲评 | docs/blind_standalone_v4/scores_reviewer.json（overall 4, substance 4） | mechanism |
| C187 | v4 已脱离定义循环 | 第七次盲评 | docs/blind_standalone_v4/scores_reviewer.json（近乎定义循环） | refuted |
| C188 | v4 给出了具体记录链 | 第七次盲评 | docs/blind_standalone_v4/scores_reviewer.json（记录—识别中介自认缺失） | refuted |
| C189 | overall 4 即可发版 | 发版判据 | docs/blind_standalone_v4/scores_reviewer.json（核心命题仍定义循环） | refuted |
| C190 | v5 可达 directness=5 且 overall 4 | 第八次盲评 | docs/blind_standalone_v5/scores_reviewer.json | mechanism |
| C191 | v5 已脱离定义循环 | 第八次盲评 | docs/blind_standalone_v5/scores_reviewer.json（缺陷转为动态命题未论证） | mechanism |
| C192 | 创造必然改写约束边界 | 第八次盲评 | docs/blind_standalone_v5/scores_reviewer.json（拒绝/吸收反例未讨论） | refuted |
| C193 | v5 已讨论失败/被吸收的创造 | 第八次盲评 | docs/blind_standalone_v5/scores_reviewer.json（未讨论） | refuted |
| C194 | v6 可达 tension=5 且 overall 4 | 第九次盲评 | docs/blind_standalone_v6/scores_reviewer.json | mechanism |
| C195 | 边界改写 vs 被吸收的界线清楚 | 第九次盲评 | docs/blind_standalone_v6/scores_reviewer.json（界线不明） | refuted |
| C196 | 三条件必要/充分性已论证 | 第九次盲评 | docs/blind_standalone_v6/scores_reviewer.json（混用未论证） | refuted |
| C197 | v7 可达 substance=5/falsifiability=5 且 overall 4 | 第十次盲评 | docs/blind_standalone_v7/scores_reviewer.json | mechanism |
| C198 | v7 的「创造」定义前后一致 | 第十次盲评 | docs/blind_standalone_v7/scores_reviewer.json（定义漂移） | refuted |
| C199 | 未被执行/采纳的不可推导差异仍算创造 | 第十次盲评 | docs/blind_standalone_v7/scores_reviewer.json（被排除） | refuted |
| C200 | v8 可达 overall 5 | 第十一次盲评 | docs/blind_standalone_v8/scores_reviewer.json（overall 5；四维 5） | mechanism |
| C201 | v8 已论证「创造₁独立于秩序」 | 第十一次盲评 | docs/blind_standalone_v8/scores_reviewer.json（只断言未论证） | refuted |
| C202 | 「参照边界」与「构成条件」的区分已论证 | 第十一次盲评 | docs/blind_standalone_v8/scores_reviewer.json（未论证） | refuted |
| C203 | 无约束集可参照时的创造₁已被交代 | 第十一次盲评 | docs/blind_standalone_v8/scores_reviewer.json（未交代） | refuted |
| C204 | 吸收“独立性”批评后 v9 仍保持 overall 5 | 第十二次盲评 | docs/blind_standalone_v9/scores_reviewer.json（overall 4） | refuted |
| C205 | 两种构成的关系是独立论证而非定义合成 | 第十二次盲评 | docs/blind_standalone_v9/scores_reviewer.json（定义合成） | refuted |
| C206 | PR 三情形提供了独立证据 | 第十二次盲评 | docs/blind_standalone_v9/scores_reviewer.json（按时序复述定义） | refuted |
| C207 | v9 的可反驳条件不是定义检验 | 第十二次盲评 | docs/blind_standalone_v9/scores_reviewer.json（定义检验） | refuted |
| C208 | v10 可重回 overall 5 | 第十三次盲评 | docs/blind_standalone_v10/scores_reviewer.json（overall 5） | mechanism |
| C209 | v10 的两个锚点是独立证据而非按结论裁剪 | 第十三次盲评 | docs/blind_standalone_v10/scores_reviewer.json（按结论裁剪） | refuted |
| C210 | 数学锚点前提已获独立理由 | 第十三次盲评 | docs/blind_standalone_v10/scores_reviewer.json（未提供） | refuted |
| C211 | 独立综合模块可构造合规 prompt 并带 provenance | module | scripts/test_standalone_synthesis.py；dgtf_engine/dgtf_v2/standalone_synthesis.py | mechanism |
| C212 | 独立综合 CLI 默认 dry-run 不花云 | CLI | scripts/test_standalone_synthesize_cli.py | mechanism |
| C213 | 引擎/App 已自动接入独立综合 | 代码检查 | scripts/standalone_synthesize.py（仅 CLI，未接入） | refuted |
| C214 | 独立综合 CLI 可端到端真云运行并写产物 | CLI --run | docs/blind_cli/answer.md；docs/ontology/standalone_cli_blind_20261105.md | mechanism |
| C215 | CLI 输出可达 overall 5 | 第十四次盲评 | docs/blind_cli/scores_reviewer.json（overall 4） | refuted |
| C216 | CLI 输出不依赖未证观察 | 第十四次盲评 | docs/blind_cli/scores_reviewer.json（依赖未证签字观察） | refuted |
| C217 | prompt 护栏能阻止未证材料观察充当核心支点 | guarded CLI | docs/ontology/standalone_cli2_blind_20261105.md；scripts/test_standalone_prompt_guard.py | mechanism |
| C218 | 加护栏后 CLI 可达 overall 5 | 第十五次盲评 | docs/blind_cli2/scores_reviewer.json（overall 4） | refuted |
| C219 | guarded CLI 提供了定义之外的独立证据 | 第十五次盲评 | docs/blind_cli2/scores_reviewer.json（支点仍是定义展开） | refuted |
| C220 | 当前总完成度/发版判断已形成 v3 报告 | docs/灵魂完成度报告_v3_20261105.md | mechanism |
| C221 | 发版就绪审计可零云聚合 gate/selftest/claims/blind 并给出 blockers | release_readiness | scripts/test_release_readiness.py；docs/release_readiness_latest.json | mechanism |
| C222 | 引擎可选 --standalone-answer 集成外部综合且不改 ready | engine flag | scripts/test_standalone_engine_flag.py；docs/ontology/standalone_engine_flag_20261105.md | mechanism |
| C223 | 外部综合默认开启 | 默认路径 | docs/ontology/standalone_engine_flag_20261105.md（默认关） | refuted |
| C224 | 外部综合会改变 answer_ready/verified | 代码审计 | docs/ontology/standalone_engine_flag_20261105.md（不改） | refuted |
| C225 | App API 可显式透传 --standalone-answer | engine_runner bool flag | scripts/test_app_standalone_opt.py；docs/ontology/app_standalone_opt_20261105.md | mechanism |
| C226 | App 默认开启外部综合 | 默认路径 | docs/ontology/app_standalone_opt_20261105.md（默认不传） | refuted |
| C227 | App UI 已有外部综合开关 | 代码检查 | docs/ontology/app_standalone_opt_20261105.md（无 UI） | refuted |
| C228 | 云 ascend 可达终点 1 | 真云 ascend | docs/cloud_endpoints_ascend_descend_latest.json；docs/ontology/cloud_ascend_descend_20261105.md | mechanism |
| C229 | 云 descend 可达终点 0 | 真云 descend | docs/cloud_endpoints_ascend_descend_latest.json | mechanism |
| C230 | 云 ascend/descend 答案 ready | 真云两跑 | docs/cloud_endpoints_ascend_descend_latest.json（均 unverified/ready=false） | refuted |
| C231 | 发版就绪审计纳入三 policy 云终点检查 | release_readiness | docs/release_readiness_latest.json；scripts/test_release_readiness.py | mechanism |
| C232 | 加倍预算可使云 ascend 变 ready | 真云 ascend | docs/cloud_ascend_budget_latest.json（848k tokens 仍 unverified/ready=false） | refuted |
| C233 | 云 ascend 状态机可加入 both 层 | 真云 ascend | docs/cloud_ascend_budget_latest.json（traversed=[0,1,both]） | mechanism |
| C234 | process_ready 按 policy 终点层判定，而非一律 all | traversal_standards | scripts/test_traversal_endpoint_standard.py；docs/ontology/traversal_endpoint_standard_20261105.md | mechanism |
| C235 | ascend/descend 必须通过 all 才 ready | 规则审计 | docs/traversal_endpoint_standard_latest.json（终点层 standard_ok 即可） | refuted |
| C236 | 终点标准修复可使 ascend 旧产物过程门为 true | 回放 | docs/ascend_policy_standard_audit_latest.json | mechanism |
| C237 | 终点标准修复就能让 ascend answer_ready | 全流程模拟 | docs/ascend_ready_simulation_latest.json（模拟 ready=true；未真跑） | partial |
| C238 | 旧 ascend pack 在新标准下模拟 ready=true | 全流程模拟 | docs/ascend_ready_simulation_latest.json | mechanism |
| C239 | 两个独立 ascend 旧产物在新标准下均模拟 ready=true | 回放 | docs/ascend_ready_simulation_latest.json；docs/ascend_ready_simulation2_latest.json | mechanism |
| C240 | 新代码真跑 process_ready 按 ascend 终点层通过 | 真云 ascend | docs/ascend_real_final_latest.json | mechanism |
| C241 | 终点标准修复后 ascend 真跑 answer_ready=true | 真云 ascend 552k | docs/ascend_real_ready_latest.json（ready=true） | mechanism |
| C242 | 答案为空是当前 ready 的直接阻断 | 真云 ascend | docs/ascend_real_final_latest.json | mechanism |
| C243 | 新代码 ascend 真跑可达 ready=true/verified | 真云 ascend 552k | docs/ascend_real_ready_latest.json | mechanism |
| C244 | 342k ascend 答案为空说明 process 修复无效 | 真云两跑对比 | docs/ascend_real_ready_latest.json；docs/ascend_real_final_latest.json（预算不足 vs 足够） | refuted |
| C245 | 新代码 descend 真跑可达 ready=true/verified | 真云 descend 438k | docs/descend_real_ready_latest.json | mechanism |
| C246 | ascend 与 descend 均已在真云 ready | 两跑 | docs/ascend_real_ready_latest.json；docs/descend_real_ready_latest.json | mechanism |
| C247 | 三 policy 均已有真云 ready/verified 证据 | 三跑 | docs/ascend_real_ready_latest.json；docs/descend_real_ready_latest.json；docs/cloud_dialectic_final_latest.json | mechanism |
| C248 | 三 policy ready 等于语义质量已验证 | 审计 | docs/blind_standalone_v8/scores_reviewer.json；docs/blind_standalone_v10/scores_reviewer.json（未证前提仍在） | refuted |
| C249 | 新 ascend/descend 答案独立盲评 A=3/B=2，均不合格 | 独立盲评 | docs/blind_ascend_descend/scores_reviewer.json；docs/ontology/blind_ascend_descend_20261105.md | mechanism |
| C250 | verified/ready 等于语义质量已验证 | 盲评 | docs/blind_ascend_descend/scores_reviewer.json（两份均不能按 ready 采信） | refuted |
| C251 | 引擎护栏可识别 B 的换对象自陈 | guard 回放 | scripts/test_self_defeat_guard_substitution.py | mechanism |
| C252 | 引擎护栏可自动识别 A 的关系未落定 | guard 回放 | docs/ontology/blind_ascend_descend_20261105.md（未加正则，避免误杀） | refuted |
| C253 | 发版就绪审计纳入新 policy 盲评 blocker | release_readiness | docs/release_readiness_latest.json | mechanism |
| C254 | 候选 vs 正式答案的 A 类矛盾可被模式识别 | candidate conflict | scripts/test_candidate_vs_answer_conflict.py；docs/candidate_vs_answer_conflict_latest.json | mechanism |
| C255 | 保存时冲突会把三处 ready 出口一起改 | 代码审计 | scripts/test_candidate_vs_answer_conflict.py；engine patch | mechanism |
| C256 | 关系问题若答案只是子问题清单，focus 门 blocked | 回放 A/B | scripts/test_relation_focus_gate.py；docs/ontology/relation_focus_gate_20261105.md | mechanism |
| C257 | 引擎会将 blocked focus 降级 ready | answer_gates + engine config | docs/ontology/relation_focus_gate_20261105.md | mechanism |
| C258 | focus 门能提升答案语义质量 | 审计 | docs/ontology/relation_focus_gate_20261105.md（只阻未综合，不生成综合） | refuted |
| C259 | 关系综合候选可从候选中生成并标 tentative | relation synthesis | scripts/test_relation_synthesis.py；docs/relation_synthesis_latest.json | mechanism |
| C260 | 关系综合候选会改变 answer_ready | 代码审计 | docs/ontology/relation_synthesis_20261105.md（明确不改） | refuted |
| C261 | 关系综合候选能提升盲评 overall | 审计 | docs/ontology/relation_synthesis_20261105.md（未盲评） | speculative |
| C262 | 灵魂完成度 v4 报告已形成：三路线真云 ready，语义未过盲评 | 报告 | docs/灵魂完成度报告_v4_20261105.md | mechanism |
| C263 | 新 ascend 外部综合 directness=5 | 盲评 C | docs/blind_ascend_new_synthesis/scores_reviewer.json | mechanism |
| C264 | 外部综合解决独立论证/经验锚点问题 | 盲评 C | docs/blind_ascend_new_synthesis/scores_reviewer.json（定义展开根本性，overall3） | refuted |
| C265 | 外部综合是 DGTF 原生答案 | provenance 审计 | docs/standalone_ascend_new.md（external_synthesis） | refuted |
| C266 | 三条真跑的实际 route 可从 pack 还原并显示 | route_view | scripts/test_route_view.py；docs/route_view_latest.json | mechanism |
| C267 | executed 与 planned run 已区分 | scheduler trace | scripts/test_layer_scheduler_visibility.py | mechanism |
| C268 | ascend 的 all 是已申请未执行，而非已执行 | 回放 | docs/route_view_latest.json（added_not_executed=[all]） | mechanism |
| C269 | md 已渲染实际层调度路线与未执行层 | route_view + save_result | docs/ontology/route_visibility_20261105.md | mechanism |
| C270 | 层跳转可任意顺序/回跳/重复，不限于 0→1→both→all | state_jumps + scheduler | scripts/test_arbitrary_jumps.py | mechanism |
| C271 | policy 跳转可任意 ascend/descend/dialectic | scheduler.request_policy | scripts/test_arbitrary_jumps.py | mechanism |
| C272 | 引擎可执行 DGTF_JUMP_PLAN 任意层序并补终点 | engine jump hook | scripts/test_arbitrary_jumps.py | mechanism |
| C273 | 默认自动调度已完全任意跳转 | 代码审计 | docs/ontology/arbitrary_jumps_20261105.md（默认仍只做状态增层） | partial |
| C274 | 状态信号可驱动非顺序跳转（0→both→all→1，all→0） | auto_request | scripts/test_arbitrary_state_jumps.py | mechanism |
| C275 | 任意跳转默认开启 | 代码审计 | docs/ontology/state_driven_arbitrary_jumps_20261105.md（enforce 时默认 on，可 off） | mechanism |
| C276 | 任意顺序组合已真云验证 | 真跑审计 | docs/ontology/state_driven_arbitrary_jumps_20261105.md（尚未） | refuted |
| C277 | 真云可按 both→0→1 任意顺序执行并兑现终点 | 真云 jump plan | docs/arbitrary_real_run_latest.json | mechanism |
| C278 | 显式跳转目标不会被启发式 skip 拦 | 真云 trace | docs/arbitrary_real_run_latest.json | mechanism |
| C279 | 任意顺序真跑同时 answer_ready | 真云审计 | docs/arbitrary_real_run_latest.json（ready=false，预算/答案空） | refuted |
| C280 | App packed 卡片显示 per-task 实际层调度路线 | app.js | scripts/test_app_route_visibility.py | mechanism |
| C281 | policy 跳转会排队并在引擎落到目标起点层 | policy jump | scripts/test_policy_jumps.py | mechanism |
| C282 | policy 跳转只是改名、不影响层执行 | 代码审计 | docs/ontology/state_driven_arbitrary_jumps_20261105.md | refuted |
| C283 | DGTF_POLICY_PLAN 可排队任意 policy 并逐层落点 | policy plan | scripts/test_policy_jumps.py | mechanism |
| C284 | policy plan 已真云验证 | 真跑审计 | docs/ontology/state_driven_arbitrary_jumps_20261105.md（尚未） | refuted |
| C285 | 新入口定义：ascend 0→1、descend 1→0、dialectic 1→0→1 | 宪章 | scripts/test_policy_start_prefix.py | mechanism |
| C286 | 旧 dialectic 0 起证据仍符合新定义 | 审计 | layer_scheduler_dialectic_real_20261104.json（legacy） | refuted |
| C287 | 新 dialectic 1→0→1 已真云验证 | 真跑审计 | 新定义后尚未跑 | refuted |
| C288 | 发版就绪审计包含新 dialectic 起点前缀 blocker | release_readiness | docs/release_readiness_latest.json | mechanism |
| C289 | 新 dialectic 1→0→1 已真云验证 | 真跑审计 | docs/release_readiness_latest.json（cloud_dialectic_start_ok=false） | refuted |
| C290 | dialectic 支持 descend/ascend 两入口固定前缀 | 宪章 | scripts/test_policy_start_prefix.py | mechanism |
| C291 | 新 dialectic 两入口均已真云验证 | 真跑审计 | docs/release_readiness_latest.json（cloud_dialectic_start_ok=false） | refuted |
| C292 | dialectic 两入口可在中间任意切换 | entry variant | scripts/test_entry_variant_jumps.py | mechanism |
| C293 | 入口变体切换已真云验证 | 真跑审计 | 新定义后尚未跑 | refuted |
| C294 | 新 dialectic 真跑第一层固定为 1 | 真云部分跑 | docs/dialectic_start_real_latest.json | mechanism |
| C295 | 新 dialectic 完整前缀 1→0→1 已真云验证 | 真云部分跑 | docs/dialectic_start_real_latest.json（start_completed=false） | refuted |
| C296 | 240k 预算足够跑完 dialectic 新前缀 | 真云部分跑 | docs/dialectic_start_real_latest.json（预算截断） | refuted |
| C297 | 入口前缀未完成时 I5 应记 NA 而非硬失败 | formal trace | scripts/dgtf_trace_check.py；dgtf_core._check_rounds | mechanism |
| C298 | 跳层/跳 policy 的调用栈语义已实现为纯状态机 | jump stack | scripts/test_jump_stack.py | mechanism |
| C299 | 引擎主循环已按跳转调用栈执行 | 代码审计 | docs/ontology/jump_stack_semantics_20261105.md（尚未接入） | refuted |
| C300 | policy 子帧到达终点后返回父路线（真跑） | 真跑日志 | docs/policy_frame_return_latest.json | mechanism |
| C301 | 子 policy 压栈后会清父快照并重跑（而非直接复用） | 代码审计 | docs/policy_force_rerun_latest.json | mechanism |
| C302 | 子 policy 压栈后会强制重跑其路线（不再直接复用快照） | 真跑 | docs/policy_force_rerun_latest.json | mechanism |
| C303 | 强制重跑子 policy 已完整到达终点并返回父路线 | 真跑 | docs/policy_force_rerun_latest.json（预算截断） | refuted |
| C304 | 跳 policy 后完成子终点再返回父路线的路由语义 | 零成本 dry run | docs/frame_routing_dry_latest.json | mechanism |
| C305 | 子 policy 清父快照后重跑并完整返回（dry 路由） | 零成本 dry run | docs/frame_routing_dry_latest.json | mechanism |
| C306 | 子 policy 完整返回已真云验证 | 真跑 | docs/policy_force_rerun_latest.json（预算截断） | refuted |
| C307 | dialectic descend 入口固定 1→0→1 并到 all（dry 路由） | 零成本 dry run | docs/dialectic_entries_dry_latest.json | mechanism |
| C308 | dialectic ascend 入口固定 0→1→0 并到 all（dry 路由） | 零成本 dry run | docs/dialectic_entries_dry_latest.json | mechanism |
| C309 | dialectic 两入口完整前缀已真云验证 | 真跑 | docs/release_readiness_latest.json（cloud_dialectic_start_ok=false） | refuted |
| C310 | 嵌套 policy 跳转按子终点逐层返回父终点（dry 路由） | 零成本 dry run | docs/nested_policy_dry_latest.json | mechanism |
| C311 | 嵌套 policy 返回已真云验证 | 真跑 | 尚无 | refuted |
| C312 | dialectic 入口可在中间切换并重执行新前缀（dry 路由） | 零成本 dry run | docs/entry_switch_dry_latest.json | mechanism |
| C313 | 入口中途切换已真云验证 | 真跑 | 尚无 | refuted |
| C314 | App 产物卡显示入口切换与 policy 帧 push/return | App | scripts/test_app_route_visibility.py | mechanism |
| C315 | packed 读数统一分类为 readout.v1（含来源） | readout catalog | scripts/test_readout_catalog.py | mechanism |
| C316 | App 产物卡显示统一读数台 | App | docs/ontology/readout_catalog_20261105.md | mechanism |
| C317 | App readout API 实际 HTTP 返回 14 类读数 | live API | docs/readout_api_live_latest.json | mechanism |
| C318 | App 读数台可下载 readout JSON | App | scripts/test_app_route_visibility.py | mechanism |
| C320 | App 2.3.8 侧边栏新版本入口 live 返回/资产齐全 | live App | docs/app_version_entry_live_latest.json | mechanism |
| C321 | 新版本入口区分 backend_changed/frontend_changed：仅后端改动时重启 | live App | docs/app_version_entry_live_latest.json；手动 mtime 注入 | mechanism |
| C322 | 新 dialectic 起点前缀 1,0,1 已真云完成；预算停在 both，未到 all | real cloud | docs/cloud_dialectic_start_real_latest.json | mechanism |
| C323 | App live 读数台固定 14 类，ontology 入列；打开读数台强制 fresh | live API/static | docs/readout_api_live_latest.json；dgtf_app/readout_catalog.py | mechanism |
| C324 | 读数台页面可显示最新成功产物 14 类统一读数 | live API | docs/dashboard_readout_live_latest.json | mechanism |
| C325 | 三入口路线每次跳转访问的层只跑一圈；多圈只能由路线再次跳回 | engine source | dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.3.1.py | mechanism |
| C326 | 真实 dialectic 运行中 layer 1 每次访问 rounds_run=1/rounds_cap=1 | real cloud | docs/layer_one_round_real_latest.json | mechanism |
| C327 | dry 路线中 1/0/both/all 可被多次访问；每次访问各层 rounds_run=1/rounds_cap=1 | dry route | docs/dry_evidence/20261105_074153_*.packed.json | mechanism |
| C328 | dry 嵌套 policy：0/1/0/1/both/all 多次访问，每次 rounds_run=1，policy 帧可返回 | dry route | docs/dry_evidence/20261105_073959_*.packed.json | mechanism |
| C329 | 真云 dialectic descend one-round 完整到达 all：1,0,1,both,all，各层 rounds_run=1/rounds_cap=1 | real cloud | docs/cloud_dialectic_one_round_full_latest.json | mechanism |
| C330 | 层访问默认 1 圈；带小目标/小问题的跳转访问可在层内多圈（上限 DGTF_LAYER_SUBGOAL_MAX，默认3），解决后回路线 | engine source | dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.3.1.py | mechanism |
| C331 | 离线灵魂验收 9/9：三入口/单圈/小目标/App读数台/真跑证据 | acceptance | docs/acceptance_dgtf_soul_latest.json | mechanism |
| C332 | dry 路由矩阵 4/4：descend 1→0、ascend 0→1、dialectic descend 1,0,1,both,all、dialectic ascend 0,1,0,both,all，均 reached_end 且各层一圈 | dry route | docs/route_matrix_dry_latest.json | mechanism |
| C333 | 零云端到端 1/1：三入口 dry 矩阵 + App Live 14 类读数，0 次云 API | zero-cloud | docs/zero_cloud_e2e_latest.json | mechanism |
| C334 | 每次层访问有结构契约：小目标/needs/done_when/max_rounds/跳转规则，并记录于 trace | visit_contract | docs/visit_contract_dry_latest.json | mechanism |
| C335 | 状态机/访问契约 4 路线 × 5000 seeds = 20000 次仿真，0 非法跳转/0 未终止，均到路线终点 | simulation | docs/state_machine_simulation_latest.json | mechanism |
| C336 | 四层池实例与层视图仍在：pools/views 均含 0/1/both/all | engine source + dry pack | scripts/test_layer_instances_present.py | mechanism |
| C337 | 30 类任务 × 300 seeds = 9000 次场景仿真，10 类任务压力，0 未终止，全部产出 route_answer_contract | simulation | docs/task_scenario_simulation_latest.json | mechanism |
| C338 | App 读数台 route 类新增访问契约与路线回答契约覆盖读数 | readout | scripts/test_readout_visit_contract.py | mechanism |
| C339 | 真实回答契约审计：20 份完成回答，平均覆盖 0.938，15 份全覆盖，5 份缺证伪条件 | audit | docs/answer_contract_audit_latest.json | mechanism |
| C340 | 回答契约缺失时 answer_ready 强制 false，并写 quality.answer_contract_missing；md 带契约审计 | engine | scripts/test_answer_contract_gate.py | mechanism |
| C341 | 任务场景扩展到 60 类 × 300 seeds = 18000 次，10 类压力，0 失败 | simulation | docs/task_scenario_simulation_latest.json | mechanism |
| C342 | 路线回答契约强制 falsifier_required，pack 含 route_answer_contract；缺失证伪条件进入 missing | engine | scripts/test_falsifier_requirement.py | mechanism |
| C343 | 18,000 次任务场景全部产出 route_answer_contract 且 falsifier_required=true | simulation | docs/task_scenario_simulation_latest.json | mechanism |
| C344 | 任务场景扩展到 106 类 × 300 seeds = 31,800 次，0 失败，全部 falsifier_required | simulation | docs/task_scenario_simulation_latest.json | mechanism |
| C345 | 充值后真云路线矩阵：descend 1→0、ascend 0→1、dialectic descend 1,0,1,both,all、dialectic ascend 0,1,0,both,all 均 start_completed/reached_end，各层一圈 | real cloud | docs/real_route_matrix_after_recharge_latest.json | mechanism |
| C346 | 真云 policy 跳转：dialectic→ascend 子帧→回 dialectic，executed 1,0,1,0,1,both,all；subgoal 契约 max_rounds=3 已记录 | real cloud | docs/real_policy_jump_subgoal_latest.json | mechanism |
| C347 | 真云回答契约修复：descend 1→0，coverage 0.25→1.0，missing_after=[]，答案仍 unverified/false | real cloud | docs/real_answer_contract_repair_latest.json | mechanism |
| C348 | App route 类显示回答契约修复：coverage_before→after、missing_before→after | App readout | scripts/test_readout_repair.py | mechanism |
| C349 | 同模型盲评修复答案：direct_answer=2、falsifier=4、residual=4、unknowns=5、process_not_answer=2；非独立人类盲评 | review | docs/blind_review_repair_latest.json | mechanism |
| C350 | 直接回答修复后同模型盲评：direct 5、falsifier 5、process_not_answer 4（此前 2/4/2） | review | docs/blind_review_direct_latest.json | mechanism |
| C351 | App→引擎→云 API 全链路真跑任务 done，产物 46,235 字符 md，读数台 14 类 | app e2e | docs/app_cloud_e2e_latest.json | mechanism |
| C352 | dialectic ascend 真云修复：0→all，契约 0.0→0.75，仍缺“整合后的回答”，answer_ready=false | real cloud | docs/real_answer_contract_repair_dialectic_latest.json | mechanism |
| C353 | dialectic 二修探针：真实 LLM 补出“整合后的回答”542 字，含证伪/残余/未判定 | real cloud probe | docs/dialectic_contract_repair2_probe.json | mechanism |
| C354 | 完整 dialectic 真云修复：0→all，契约 0.0→1.0，missing_after=[]，answer_ready=false | real cloud | docs/real_contract_repair_full_dialectic_latest.json | mechanism |
| C355 | 真实多圈尝试：executed 1,0,1，15 分钟墙钟暂停，未观测到完成多圈；不得宣称多圈已验证 | real cloud | docs/real_multiround_attempt_latest.json | mechanism |
| C356 | 跨模型（同供应商）盲评完整 dialectic 答案：direct 3、falsifier 4、process_not_answer 4；非独立 | review | docs/cross_model_review_latest.json | mechanism |
| C357 | 明确判断收敛探针：跨模型盲评 direct 3→4、falsifier 5，仍非独立 | review | docs/cross_model_review_committed_latest.json | mechanism |
| C358 | Qwen 独立外部盲评：qwen-plus，independent=true，direct 4、falsifier 5、process 5；答案 SHA256 校验通过 | external review | docs/external_blind_review_latest.json | mechanism |
| C359 | 状态驱动跳层仿真 2000 场景：全部发生跳转、全部到终点、0 死路 | simulation | docs/state_driven_jump_simulation_latest.json | mechanism |
| C360 | 层内多圈螺旋仿真 10000 场景：默认1圈、小目标最多3圈、0 违规 | simulation | docs/layer_spiral_simulation_latest.json | mechanism |
| C361 | 整体命题收敛仿真实测：候选答案 theorem audit coverage 1.0 | simulation | docs/thesis_convergence_simulation_latest.json | mechanism |
| C362 | 真云状态驱动跳层：0→1→0→both→all；状态请求 both/all；层1/both 各3圈；终点 reached_end | real cloud | docs/real_state_driven_jump_latest.json | mechanism |
| C363 | 真云整体命题收敛：thesis_repair 0.75→1.0，答案 1637 字，ascend 0→1 | real cloud | docs/real_thesis_convergence_latest.json | mechanism |
| C364 | App 读数台 route 类显示整体命题收敛 | App readout | scripts/test_readout_thesis.py | mechanism |
| C365 | 路线契约仿真 10000 场景：固定入口/起点/终点/前缀、中间任意层与 policy 跳，0 违规 | simulation | docs/route_contract_simulation_latest.json | mechanism |
| C366 | App 读数台显示固定入口/起点/终点契约审计 | App readout | scripts/test_readout_route_contract.py | mechanism |
| C367 | 状态驱动自动 policy 选择仿真 5000 场景：2089 次自动 policy 跳，0 违规 | simulation | docs/policy_auto_simulation_latest.json | mechanism |
| C368 | 真云自动 policy 触发：ascend→descend→ascend，2 次 policy_frame_push；20 分钟墙钟暂停，未到 all | real cloud | docs/real_policy_auto_attempt_latest.json | mechanism |
| C369 | policy 子帧返回仿真 10000 场景：4123 次 policy 跳、8233 push/return、0 违规、0 未返回 | simulation | docs/policy_frame_return_simulation_latest.json | mechanism |
| C370 | 真云自动 policy 完整：2 次 push、2 次 return，reached_end=all；终点后仍有 3 层泄漏已单列 | real cloud | docs/real_policy_auto_complete_latest.json | mechanism |
| C371 | 解决停止仿真 10000 场景：到终点不停止，解决/收敛才停止，0 误停 | simulation | docs/solve_stop_simulation_latest.json | mechanism |
| C372 | 真实 pack 停止判定：2 停止（契约1+命题收敛）、1 检查点（到终点未收敛）、1 继续 | real cloud | docs/real_solve_stop_latest.json | mechanism |
| C373 | App 读数台显示停止/检查点原因 | App readout | scripts/test_readout_solve_stop.py | mechanism |
| C374 | 两层螺旋仿真：小螺旋 10000、大螺旋 10000；小螺旋完成即停/上限 unfinished，大螺旋 checkpoint 不硬停 | simulation | docs/two_level_spiral_simulation_latest.json | mechanism |
| C375 | 引擎默认恢复层内小螺旋（DGTF_LAYER_ONE_ROUND=0，DGTF_SMALL_SPIRAL_MAX=3） | engine | scripts/test_small_spiral_default.py | mechanism |
| C376 | 真云小螺旋：0层3圈目标达成停止、1层3圈上限；未到 all 但命题收敛+契约1.0 触发 stop | real cloud | docs/real_small_spiral_latest.json | mechanism |
| C377 | 最少圈数策略仿真：10000 场景，平均计划 2.25→自适应 1.847，0 越界 | simulation | docs/minimal_big_spiral_simulation_latest.json | mechanism |
| C378 | 自动大螺旋外层仿真：10000 场景，平均 1.522 次路线尝试，0 次未解决即停 | simulation | docs/minimal_big_spiral_simulation_latest.json | mechanism |
| C379 | 大螺旋外层跑器仿真：5000 场景，平均 2.2 次尝试，4776 停止，0 错误停止 | simulation | docs/big_spiral_runner_simulation_latest.json | mechanism |
| C380 | 大螺旋外层 CLI dry：4 条路线依次尝试，均 checkpoint，达到上限未停 | simulation | docs/big_spiral_cli_latest.json | mechanism |
| C381 | 真实多路线外层：descend 第一尝试即收敛，外层 attempt1 停止（契约1+命题收敛） | real cloud | docs/big_spiral_real_latest.json | mechanism |
| C382 | 真实检查点换路：descend 未到终点→ascend 到终点未收敛→上限退出；0 误停 | real cloud | docs/big_spiral_switch_real_latest.json | mechanism |
| C384 | 外层按状态选路线：10000 场景；终点未收敛 100% 选 dialectic；无答案 0 次选 descend；非固定循环 | simulation | docs/route_selector_simulation_latest.json | mechanism |
| C385 | 真实状态选路：descend→dialectic_descend 并重复 dialectic_descend，4 次未收敛；非固定 ascend 循环 | real cloud | docs/big_spiral_selector_real_latest.json | mechanism |
| C386 | 截断语义：paused/budget_hit → stop=false、action=resume；runner 不换路不误停 | unit | scripts/test_paused_resume.py | mechanism |
| C387 | 真实截断：低预算 attempt1 paused/budget_hit → resume，外层不换路 | real cloud | docs/big_spiral_paused_real_latest.json | mechanism |
| C388 | 真实暂停自动续跑：attempt1 paused → attempt2 同路线 descend（resume_of=1），未换路；仍截断 | real cloud | docs/big_spiral_resume_real_latest.json | mechanism |
| C389 | 真实暂停→同路线续跑→收敛停止：attempt1 descend paused；attempt2 descend resume_of1，契约1、命题收敛、stop | real cloud | docs/big_spiral_resume_complete_real_latest.json | mechanism |
| C390 | ckpt 按 pack id+question 绑定，拒绝错问题/缺 id；不按 mtime 猜 | unit | scripts/test_ckpt_binding.py | mechanism |
| C391 | 小螺旋 unfinished 写入 pack 并影响大螺旋选路：未完成时优先 dialectic 整合 | unit | scripts/test_small_spiral_unfinished.py | mechanism |
| C392 | 真实 pack 回放：descend checkpoint → 状态选 dialectic_descend → 收敛 stop | replay | docs/big_spiral_switch_converge_replay_latest.json | mechanism |
| C393 | minimal_spiral opt-in 接入引擎 round_log：边际不足提前停，默认 off | unit | scripts/test_minimal_engine_wiring.py | mechanism |
| C394 | 被 uncovered gate 推迟的自然停因写入 view 候选字段，避免只剩预算理由 | unit | scripts/test_deferred_stop_reason.py | mechanism |
| C395 | 真实 pack：最终预算停，但自然停因“修行目标已达成”在 deferred_stop_reason 保留 | real cloud | docs/real_deferred_stop_latest.json | mechanism |
| C396 | 真实自然停：layer0 2/3圈，最终 stop_reason=修行目标已达成（非预算） | real cloud | docs/real_natural_stop_latest.json | mechanism |
| C397 | 真实多轮续跑：3 次同路线 descend，resume_of=1/2，未换路 | real cloud | docs/big_spiral_multiresume_real_latest.json | mechanism |
| C398 | P6：到终点+截断+无 ckpt → 不作 resume，按检查点换路（checkpoint_only） | replay | docs/real_p6_fallback_latest.json | mechanism |
| C399 | 活真跑 P3：descend 终点未收敛→P6检查点→状态选 dialectic_descend→收敛 stop | real cloud | docs/real_p3_switch_converge_latest.json | mechanism |
| C400 | 边界矩阵 10000：stop/resume/checkpoint 组合全合法，0 错误 | simulation | docs/boundary_matrix_simulation_latest.json | mechanism |
| C401 | P5 人工评审包已准备，明确 AI 不代签 | doc | docs/P5_human_review_package.md | mechanism |
| C402 | 细粒度证据矩阵：P0/P1/P2/P3/P4/P6 逐项证据+观测值；P3 活真跑字段齐全 | doc+test | docs/boundary_evidence_matrix.json | mechanism |
| C403 | 状态层跳探索策略：100% 覆盖、avg 2.49 访问；旧策略 50.3% | simulation | docs/state_jump_policy_simulation_latest.json | mechanism |
| C404 | 路线 bandit 20k：86.28% 仍低于固定循环94.65%；上下文信号不足，负结果 | simulation | docs/route_bandit_simulation_latest.json | mechanism |
| C405 | 信心组合选路：成功94.41%≈固定94.42%，平均尝试2.083<2.335 | simulation | docs/route_portfolio_simulation_latest.json | mechanism |
| C406 | state_jump_policy 以 DGTF_STATE_JUMP_EXPLORE 接入 LayerScheduler.auto_request，默认 off | engine | scripts/test_state_jump_engine.py | mechanism |
| C407 | 真实状态探索请求未访问层 both；预算在到达前截断，未完成覆盖 | real cloud | docs/real_state_explore_latest.json | mechanism |
| C408 | 目标导向：goal 49.86% > coverage34.06%/random33.47%，avg actions6.4<7.03；有进展时重复 | simulation | docs/goal_directed_simulation_latest.json | mechanism |
| C409 | 目标导向层跳 opt-in：有新增重复本层、无新增探索未覆盖层；默认 off | engine | scripts/test_goal_jump_engine.py | mechanism |
| C410 | 真实目标导向：0有新增→重复0两次；无新增→探索both；both有新增→重复both | real cloud | docs/real_goal_jump_latest.json | mechanism |
| C411 | 真实目标导向终局：重复0/both、停滞探索both；未到all但契约1.0+命题收敛→stop | real cloud | docs/real_goal_result_latest.json | mechanism |
| C412 | 策略层动态平衡：meta63.73% > progress50.84/coverage35.44；子目标提示使策略逼近 oracle81% | simulation | docs/meta_strategy_simulation_latest.json | mechanism |
| C413 | 子目标信号从问题文本推断（关系→dialectic，设计→ascend），接入选路评分 | unit | scripts/test_subgoal_signal.py | mechanism |
| C414 | 真实子问题聚合 orcale 需求：190800 六个子问题→integration，选路 dialectic_descend | replay | docs/real_subgoal_route_replay_latest.json | mechanism |
| C415 | 真实子目标选路：descend 检查点→dialectic_ascend 收敛 stop，非固定候选 | real cloud | docs/real_subgoal_selector_latest.json | mechanism |
| C416 | dgtf_oracle：由问题/子问题构造的可应用机制；20k 单次45.76%；真实回放 dialectic 族一致 | simulation+replay | docs/dgtf_oracle_simulation_latest.json | mechanism |
| C417 | dgtf_oracle 作为 CLI selector：descend→dialectic_descend 连选，跳固定 cycle | dry | docs/big_spiral_dgtf_oracle_dry_latest.json | mechanism |
| C418 | 真实 dgtf_oracle CLI：descend检查点→dialectic_descend收敛 stop；822s | real cloud | docs/big_spiral_dgtf_oracle_real_latest.json | mechanism |
| C419 | dgtf_oracle 同族方向校准：真实P3检查点包选 dialectic_ascend，精确命中真实第二条 | replay | docs/real_dgtf_oracle_p3_replay_latest.json | mechanism |
| C420 | dgtf_oracle 标签准确率扫描：50%→68.9%，80%→87.1%，100%→100% oracle | simulation | docs/dgtf_oracle_accuracy_sweep_latest.json | mechanism |
| C421 | dgtf_oracle 中间跳转：construct→1/ascend，integration→both/dialectic；engine DGTF_ORACLE_JUMPS opt-in | unit | scripts/test_dgtf_oracle_jump.py | mechanism |
| C422 | 真实 dgtf_oracle 中间跳转：integration→both→all，四层到达，契约1.0+收敛 stop | real cloud | docs/real_oracle_jumps_latest.json | mechanism |
| C423 | I5 元数据补全：oracle跳转后空 view0 补 rounds_run/cap/stop_reason，标记 reconstructed | unit | scripts/test_view_metadata.py | mechanism |
| C424 | 新真跑 oracle 跳转包严格 I5 通过：fidelity1.0、hard_failures=0、0→1→0→both→all | real cloud | docs/real_oracle_jumps_i5_pass_latest.json | mechanism |
| C425 | 多来源 oracle 融合负结果：朴素融合66.6%，低于最佳单源77.6%；融合需校准 | simulation | docs/oracle_sources_simulation_latest.json | mechanism |
| C426 | 可靠性校准融合：91.98% > 最佳单源83.14%；log-odds 权重 question1.01/dec1.24/runtime0.833 | simulation | docs/oracle_sources_calibrated_latest.json | mechanism |
| C427 | 校准融合接入 dgtf_oracle（choose_fused/CLI selector）：construct→ascend，integration→dialectic | unit | scripts/test_dgtf_oracle_fused.py | mechanism |
| C428 | 真实融合 oracle：descend检查点→fused选ascend→收敛 stop；411s | real cloud | docs/big_spiral_oracle_fused_real_latest.json | mechanism |
| C429 | 真实 oracle 案例矩阵：4/4 两次尝试收敛；4 种路线组合；n=4 不宣称优劣 | real cloud | docs/real_oracle_case_matrix_latest.json | mechanism |
| C430 | n=4 真实统计：4/4成功、Wilson CI 0.51–1.0、bootstrap p=0.593，不宣称融合显著更优 | real cloud | docs/oracle_stats_n4_latest.json | mechanism |
| C431 | oracle 默认切换规则：n>=20、配对CI、墙钟>=20%、family>=0.8、严格I5、人类签署；n=4不满足 | doc | docs/oracle_switch_decision_rule.md | mechanism |
| C432 | 真实场景批量仿真：395 pack→10k；fused99.82% vs heuristic91.29%，配对+8.54pt CI>0 | simulation | docs/real_scenario_simulation_latest.json | mechanism |
| C433 | 全历史I5审计：395包，347 clean/48 fail（含I5/I6），不静默冒充全通过 | audit | docs/historical_i5_audit_latest.json | mechanism |
| C434 | CLI 默认切换 dgtf_oracle_fused：用户明确授权（仿真10k+真实4例） | engine | scripts/test_default_fused.py | mechanism |
| C435 | 历史48失败包修复：30可修（I5/I6），18个I2/I3不可伪造修复，保留原始 | audit | docs/history_repair_audit_latest.json | mechanism |
| C436 | 并发锁：同问题互斥、不同问题并行；DGTF_RUN_ID + 自有 pack 绑定；双 dry 任务隔离 | test | scripts/test_concurrency.py | mechanism |
| C437 | 运维：30修复副本全clean入专用门禁检查；预算档low/med/high；App oracle面板；锁死恢复 | ops | scripts/test_ops_panel.py | mechanism |
| C438 | 真实云双并发：两进程各~52k tokens，unique run id/pack，oracle_panel 均写入，无覆盖 | real cloud | docs/real_dual_concurrency_latest.json | mechanism |
| C439 | 真实云双并发 medium：两进程 unique pack，均契约1.0+命题收敛 stop，总约24万tokens | real cloud | docs/real_dual_concurrency_converged_latest.json | mechanism |
| C440 | 任务paused UI/API：发送键暂停态、点击resume接口、ckpt续跑、预算提升 | code | scripts/test_paused_ui.py | mechanism |
| C441 | App预算守卫尊重显式低max_tokens：raw/est<=120k；无显式时默认不变 | test | scripts/test_budget_guard.py | mechanism |
| C442 | App真实paused E2E：low任务status=paused→resume新任务running | real app | docs/real_paused_ui_e2e_latest.json | mechanism |
| C443 | 产物md新设计：顶部当前版本运行摘要（run_id/选择器/need/路线/停止/契约/预算/provenance/packed追溯） | engine | scripts/test_md_design.py | mechanism |
| C444 | 在线来源校准：来源漂移下adaptive86.19% > static77.04% > best single79.34%；权重随反馈更新 | simulation | docs/oracle_online_calibration_latest.json | mechanism |
| C445 | 在线校准接入DGTFOracle：收敛结果弱反馈更新来源权重并持久化，choose_fused使用在线权重 | test | scripts/test_online_oracle_integration.py | mechanism |
| C446 | 对抗来源下可信门控：排除acc<0.5来源，83.36% > static82.92% | simulation | docs/oracle_confidence_gate_latest.json | mechanism |
| C447 | 主动探针：低置信先取证，92.51% vs 被动86.22%，探针率10.3% | simulation | docs/oracle_active_probe_latest.json | mechanism |
| C448 | 真实包一致性审计：119包中oracle预测family与实际路线仅42.86%一致，标记为标签/执行错位边界 | audit | docs/oracle_real_consistency_latest.json | mechanism |
| C450 | 真实n=20 fused medium：20/20 stop+契约1.0，总tokens约234万；非配对比较 | real cloud | docs/real_n20_success_matrix_latest.json | mechanism |
| C451 | 真实配对fused vs heuristic n20：均20/20收敛契约1.0；token均值119508 vs120420，无显著优越 | real cloud | docs/real_paired_fused_vs_heuristic_latest.json | mechanism |
| C452 | 配对质量审计：fused/heuristic各20均unverified、ready0；契约覆盖1.0不等于verified答案 | real cloud | docs/real_paired_quality_latest.json | mechanism |
| C453 | 配对质量代理分：fused0.776 vs heuristic0.780，几乎相等；非外部真值 | real cloud | docs/real_paired_quality_proxy_latest.json | mechanism |
| C454 | oracle决策改为任务需求+当前状态：一致select；冲突probe；dialectic桥接 | test | scripts/test_oracle_task_state.py | mechanism |
| C455 | 任意四层跳转：任务need+当前状态评分，允许回跳/重访，记录from→path；v2 schema | test | scripts/test_oracle_jump_arbitrary.py | mechanism |
| C456 | 跳转policy也由任务+状态决定：descend/ascend/dialectic评分，不写死映射 | test | scripts/test_oracle_jump_policy.py | mechanism |
| C457 | oracle跳转与状态机一致：任意层/回跳+policy queue；不再只限未访问层 | test | scripts/test_oracle_jump_consistency.py | mechanism |
| C458 | JumpStack正式接入LayerScheduler：request_jump压栈/执行弹栈/policy压栈/snapshot保留帧 | test | scripts/test_jump_stack_integration.py | mechanism |
| C459 | 帧栈resume：真实paused→resume depth2；恢复后已完成层帧回收；旧ckpt空恢复兼容；pending单触发 | test | scripts/test_jump_stack_resume_guard.py | mechanism |
| C460 | 落盘前settle帧栈：回收已完成层帧，解决真实resume final depth2残留 | test | scripts/test_jump_stack_settle.py | mechanism |
| C461 | 最终真实paused→resume：final jump_stack depth=1/root_done/stop；帧栈闭环 | real cloud | docs/jump_stack_final_verify_latest.json | mechanism |
| C462 | 引擎集成桥：budget tiers + oracle_panel审计字段 + 幂等在线学习 | test | scripts/test_engine_bridge.py | mechanism |
| C463 | 引擎级预算档--budget-tier + 引擎直跑QuestionLock；CLI持锁时DGTF_OUTER_LOCK跳过 | test | scripts/test_engine_locked_budget.py | mechanism |
| C464 | 主动探针执行：从已有pools/retrieval取证，注入answers/unknown后重决策 | test | scripts/test_oracle_probe_exec.py | mechanism |
| C465 | 探针新证据源：读取 agent_knowledge.jsonl（Search/Fetch沉淀），命中后注入状态 | test | scripts/test_oracle_probe_knowledge.py | mechanism |
| C466 | 主动探针refresh：无证据时调用注入fetcher抓新证据并回读知识库 | test | scripts/test_oracle_probe_refresh.py | mechanism |
| C467 | 真实探针联网：DeepSeek Harness查询→2条知识→probe hits2(knowledge) | real web | docs/oracle_probe_live_refresh_latest.json | mechanism |
| C468 | BigSpiralRunner端到端：probe命中5条知识→路线descend→dialectic_ascend | simulation | docs/probe_route_change_latest.json | mechanism |
| C469 | 真实CLI引擎+实时Search/Fetch：probe hits3→路线descend→ascend | real web | docs/probe_engine_real_e2e_latest.json | mechanism |
| C470 | 引擎pack.oracle_panel记录probe审计（probe/n/applied），不重复联网 | test | scripts/test_engine_probe_audit.py | mechanism |
| C471 | App oracle面板显示probe n/refreshed/action/policy | test | scripts/test_app_oracle_probe.py | mechanism |
| C472 | v2产物报告显示oracle action/policy/path/probe审计 | test | scripts/test_report_v2_probe.py | mechanism |
| C473 | 标签验证协议 v1：20行评分包（空标签）+外部基准schema+配对统计器 | docs | scripts/test_label_protocol.py | mechanism |
| C474 | DSH+Qwen双盲评20组：22/40同意；fused52.5 vs heuristic60，p0.844；非人类/外部真值 | AI review | docs/joint_label_review_latest.json | mechanism |
| C475 | 输出流失诊断：过程3793字→最终1328字，保留35.5%，子问题覆盖40.6% | audit | docs/output_loss_diagnosis_latest.json | mechanism |
| C479 | 审计三层：runtime/pre-output/post-output，运行中留痕/输出前检查/输出后追溯 | test | scripts/test_audit_stages.py | mechanism |
| C480 | 暂存发布基础设施：stage→post-output audit→publish/block；尚未接引擎 | test | scripts/test_publication_stage.py | mechanism |
| C481 | 输出调度层最小版：collect/select/synthesize/constrain/verify/render；只抽取不生成 | test | scripts/test_output_scheduler.py | mechanism |
| C482 | 调度影子对比：retention110.1pct、coverage53.3pct，优于当前但<70；不正式切换 | audit | docs/output_scheduler_eval_latest.json | mechanism |
| C483 | 阶段5调度输出双盲评：current3/10 solved，scheduler0/10；调度输出不优，不切换 | AI review | docs/scheduler_output_review_latest.json | mechanism |
| C484 | 输出调度冻结guard：DGTF_OUTPUT_SCHEDULER=off可关闭，shadow只记录不覆盖md | test | scripts/test_output_scheduler_guard.py | mechanism |
| C485 | v2报告融合调度补充：证据/不确定性/动作单列，不替换主答案 | test | scripts/test_report_v2_supplement.py | mechanism |
| C486 | App展示调度补充证据/不确定/动作计数，不替换主答案 | test | scripts/test_app_output_schedule.py | mechanism |
| C487 | 三处一致性：pack.output_schedule、v2补充段、App补充计数一致 | real dry | docs/output_consistency_latest.json | mechanism |
| C488 | 输出模式骨架：shadow/full/lean/hybrid/replace；全量拼接与替换v2均保留 | test | scripts/test_output_modes.py | mechanism |
| C489 | 三模式端到端：replace/full替换v2，hybrid保留v2+补充 | real dry | docs/output_modes_e2e_latest.json | mechanism |
| C490 | 输出模式可见：v2报告与App均显示 output_mode | test | scripts/test_output_mode_visibility.py | mechanism |
| C491 | 输出模式外部评审包：10例×4模式，标签留空，不冒充通过 | artifact | docs/output_mode_review_pack.csv | mechanism |
| C492 | 外部验证层：AI/规则自动验证+人类签署最高权；当前人类0签署 | test | scripts/test_external_validation.py | mechanism |
| C493 | 外部基准适配器：校验/ready/awaiting/invalid，不伪造缺失外部标签 | test | scripts/test_external_benchmark_adapter.py | mechanism |
| C494 | 外部验证可见：v2报告/App显示状态/权威/人类要求 | test | scripts/test_external_validation_visibility.py | mechanism |
| C495 | 人类签署通道：请求/签署/查询，reviewer与label校验，authority=human_signoff | test | scripts/test_human_signoff.py | mechanism |
| C496 | 人类签署集成App：侧边栏按钮+签署页+GET/POST接口 | test | scripts/test_signoff_app.py | mechanism |
| C497 | 自动外部基准：20条AI代理记录通过适配器ready | test | docs/external_benchmark_validation_latest.json | mechanism |
| C498 | 新版本按钮：build_stamp+localStorage确认，载入后不再重复显示 | test | scripts/test_app_version_ack.py | mechanism |
| C499 | 产物自动验证后自动写入待签署库；App显示自动验证状态 | real dry | scripts/test_signoff_pipeline.py | mechanism |
| C500 | 外部验证App独立页：侧边栏按钮+searchbar布局+GET /api/external/validation | test | scripts/test_external_validation_app.py | mechanism |
| C501 | 外部验证三模块页面内配置：规则/AI双评/外部基准，GET/POST config | test | scripts/test_external_config.py | mechanism |
| C502 | 外部验证独立库：rules/ai/benchmark 各自结果文件与页面 | test | docs/external_libs | mechanism |
| C503 | 待签署请求附三模块综合详情（rules/ai/benchmark） | test | scripts/test_combined_signoff.py | mechanism |
| C504 | 强追溯：provenance.run_id + md/packed sha256侧车 + 签署账本hash链 | test | scripts/test_trace_chain.py | mechanism |
| C505 | 强追溯验证：历史2条Ed25519签名有效，篡改可检测 | test | scripts/test_strong_trace.py | mechanism |
| C506 | 真实Edge浏览器E2E：抽屉/签署库/已签署详情/外部AI详情/新版本按钮隐藏 | real browser | docs/browser_e2e_latest.json | mechanism |
| C507 | 按签署人独立密钥：reviewer_hash绑定，换名验证失败 | test | scripts/test_human_reviewer_binding.py | mechanism |
| C508 | 时间戳接口骨架：离线mock可验证，篡改失败；真实TSA未配置 | test | scripts/test_timestamp_anchor.py | mechanism |
| C509 | 自建局域网TSA：Ed25519 token，hash校验，trust_scope=lan | test | scripts/test_lan_tsa.py | mechanism |
| C510 | App启动时按tsa_config自动拉起LAN TSA；已有实例复用 | test | scripts/test_tsa_autostart.py | mechanism |
| C511 | 旧3条签署标注为app-signed；账本不改写 | test | docs/signoff_signature_annotations.json | mechanism |
| C512 | LAN TSA要求共享token；过期PID清理；stop_app扫描残留 | test | scripts/test_lifecycle_cleanup.py | mechanism |
| C513 | 浏览器E2E纳入门禁；App不可达时SKIP | test | scripts/gate_browser_e2e.py | mechanism |
| C514 | 公共RFC3161时间戳：FreeTSA token/签名/摘要/证书链验证 | test | docs/rfc3161_latest.json | mechanism |
| C515 | 待签署UI真实浏览器签署：ed25519-human + RFC3161 | test | docs/pending_sign_e2e_latest.json | mechanism |
| C516 | 公共RFC3161失败自动切LAN TSA，标注fallback_from | test | scripts/test_timestamp_fallback.py | mechanism |
| C517 | 数据备份/恢复：AES-GCM口令 + manifest哈希 | test | scripts/test_backup_restore.py | mechanism |
| C518 | 密钥导出/导入/轮换：旧签名仍可验证 | test | scripts/test_key_admin.py | mechanism |
| C519 | 远端更新：签名清单+下载SHA校验，不自动安装 | test | scripts/test_update_check.py | mechanism |
| C520 | 浏览器E2E每日计划任务：App不可达时先拉起再跑 | test | scripts/test_scheduled_e2e.py | mechanism |
| C521 | 工程化：备份/密钥/更新/指标/TLS/OTS/定时/多用户/WebAuthn | test | docs/fidelity_gate_latest.json | mechanism |
| C522 | 用户管理/WebAuthn UI：虚拟Authenticator注册+验证+签署 | test | docs/webauthn_e2e_latest.json | mechanism |
| C523 | GitHub远端更新：update-manifest分支+签名manifest+SHA下载 | test | docs/update_github_latest.json | mechanism |
| C524 | OTS升级探测：PendingAttestation升级，Bitcoin确认后trusted | test | docs/ots_upgrade_latest.json | mechanism |
| C525 | 物理断网脚本：管理员禁用/恢复网卡；当前未执行 | test | scripts/physical_offline_test.ps1 | mechanism |
| C526 | 2.4.1 可安装包：构建/签名/GitHub发布 | test | docs/release_2.4.1.json | mechanism |
| C527 | 自动安装/回滚：替换代码目录，保留docs/dgtf_memory | test | scripts/test_updater.py | mechanism |
| C528 | 干净目录安装验证：install.ps1 + health + 2.4.1 | test | docs/clean_install_latest.json | mechanism |
| C529 | 用户管理UI：浏览器添加/角色/停用/enforce切换 | test | docs/users_ui_latest.json | mechanism |
| C530 | 关闭标签只提示；停服务仅显式按钮 | test | scripts/test_explicit_close.py | mechanism |
| C531 | 首屏右上角关闭按钮：确认后停App+TSA | test | docs/close_button_latest.json | mechanism |
| C532 | 电源菜单：关机停服务并尝试关标签；重启保留标签 | test | docs/power_menu_latest.json | mechanism |
| C534 | 人类签署备注在已签署详情中显示；签名仍为 ed25519-human | test | docs/signoff_comment_ui_latest.json | mechanism |
| C535 | 首屏欢迎语+输入框整体在视口上下左右居中 | test | docs/home_center_latest.json | mechanism |
| C536 | 首屏以输入框为基准整体居中（欢迎语在上方） | test | docs/home_center_latest.json | mechanism |
| C537 | P1/P2：冷启TSA、密钥备份恢复、私有包、多签署样本、App备份恢复、历史文档清理 | test | docs/*_latest.json | mechanism |
| C538 | 外部基准：GSM8K公开3题，参考答案存在3/3，严格终答2/3，来源URL留存 | test | docs/external_benchmark_latest.json | mechanism |
| C539 | 输出质量：直给题答案归一+事实/数学独立答案提示，GSM8K严格3/3 | test | docs/external_benchmark_latest.json | mechanism |
| C540 | 外部基准在App外部验证留痕，并生成待人类签署请求；人类签署最高 | test | docs/external_benchmark_app_latest.json | mechanism |
| C541 | 全局截图：App运行期Ctrl+Alt+A注册系统热键，浏览器内外均生效 | test | docs/global_hotkey_latest.json | mechanism |
| C542 | 库排序：最新入库在前、入库时间、来源可点击；签署逐题明细 | test | docs/library_sort_latest.json | mechanism |
| C543 | AI双评全自动：App服务每120s评审新产物，DSH+Qwen，基线不回填 | test | docs/external_libs/ai.json | mechanism |
| C544 | 外部验证层在引擎产物生成时完成规则+AI双评+外部基准后才创建人类签署 | test | docs/external_pipeline_latest.json | mechanism |
| C545 | DSH Agent总验证检查规则/AI/外部基准，完成后再创建人类签署 | test | docs/external_guardian_latest.json | mechanism |
| C546 | DSH Agent总验证包含产物自评（self_eval）后再交人类签署 | test | docs/external_guardian_selfeval_latest.json | mechanism |
| C547 | DSH Agent总验证独立页/库/配置，可查记录、自评、设置 | test | docs/external_guardian_page_latest.json | mechanism |
| C548 | 签署请求答案摘要/answer_sha 绑定真实答案；链路顺序 bridge→guardian→human | test | docs/link_audit_latest.json | mechanism |
| C549 | DSH Agent总验证由App DSH headless Agent进程执行，失败才回退模型；含产物自评 | test | docs/dsh_agent_guardian_pipeline_latest.json | mechanism |
| C550 | App发布文档一致性：release note/CHANGELOG/NAMING/cache tag全部对齐2.4.1 | test | docs/dsh_agent_guardian_pipeline_latest.json | mechanism |
| C551 | 外部验证四模块均有独立页/库/配置：概况/筛选/详情/导出/保存/人类状态 | test | docs/external_modules_advanced.json | mechanism |
