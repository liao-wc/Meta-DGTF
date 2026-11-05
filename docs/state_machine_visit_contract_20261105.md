# DGTF 状态机跳转契约（2026-11-05）

> 目的：把“跳层/跳 policy”从自由跳动，变成每次访问都有目标、有产出、有完成判据、有下一步规则；最终由目标路线回答用户问题。

## 1. 三层结构

    用户问题
      ↓
    目标路线（descend / ascend / dialectic）
      ↓
    访问契约（本次去哪层、为什么、要交什么、何时完成/跳转）
      ↓
    状态机跳转（0 / 1 / both / all 与 policy 帧）
      ↓
    路线答案契约（如何回答用户问题）

## 2. 目标路线

| policy | 起点 | 终点 | 路线目标 |
|---|---|---|---|
| descend | 1 | 0 | 从确定进入未知，最终把不能确定的部分带回 0 |
| ascend | 0 | 1 | 从空无构造确定，最终交付可检验结构/证据 |
| dialectic | descend/ascend 前缀 | all | 交替生成，整合为 all，保留张力与未判定 |

## 3. 每次访问契约

每次层访问生成 dgtf.visit_contract.v1：

    {
      "user_question": "用户问题",
      "route_policy": "dialectic",
      "layer": "both",
      "subgoal": "让冲突并置，保留未裁决张力，尝试第三候选",
      "needs": ["tensions", "third_candidate", "suspensions", "premature_closures"],
      "done_when": ["至少一条张力被保留或裁决理由成立", "记录是否过早闭合"],
      "max_rounds": 3,
      "jump_rules": {"no_tension": "1", "premature_closure": "0"},
      "route_end": "all"
    }

- 无小目标：max_rounds = 1；
- 有跳转小目标：max_rounds = 3；解决后回路线；
- 契约写入 layer_scheduler.trace[action=visit_contract]，App 可审计。

## 4. 每层要交付什么

| 层 | 目标 | 必须提供 | 完成判据 | 未完成时跳转 |
|---|---|---|---|---|
| 0 | 识别未知/边界 | unknown_kinds, boundary, falsifiers, retained_zero | 至少一类未知被命名 + 边界理由 | 无未知→1；矛盾→both |
| 1 | 构造可检验结构 | subquestions, claims, evidence, decidability | 命题/子问题 + 证据或缺口 | 缺证→0；矛盾→both |
| both | 保留张力/第三候选 | tensions, third_candidate, suspensions, premature_closures | 张力保留或裁决理由 | 无张力→1；过早闭合→0 |
| all | 整合回答 | answer, decision, integration_mode, residual_risks, provenance, falsifiers | 直接回应用户问题 + 残余风险 + closure/reconstruction | 缺答→both；缺证→1；未解张力→both |

## 5. 每个 policy 额外要求

| policy | 额外 needs | 路线答案必须包含 |
|---|---|---|
| descend | certainty_to_unknown, what_breaks, residual_0 | 确定部分、被打破部分、退回 0 的残余、证伪条件 |
| ascend | empty_potential, construction_path, testable_1 | 从 0 构造的结构、证据/动作、空白、证伪条件 |
| dialectic | prefix_contrast, tension_preserved, all_integration | 整合回答、保留张力/未判定、残余风险、证伪条件 |

## 6. 状态机跳转规则

    当前访问结果
      ├─ done                     → advance（沿路线下一层）
      ├─ no_unknown / needs_structure → 1
      ├─ missing_evidence         → 0
      ├─ contradiction / over_closure → both
      ├─ no_tension               → 1
      ├─ missing_answer / cannot_integrate → both
      ├─ unresolved_tension       → stay（受 max_rounds 限制）
      └─ blocked / return          → 返回父路线或暂停

优先级：

1. 入口前缀未完成：先补前缀；
2. 明确缺证：跳 0；
3. 明确矛盾：跳 both；
4. 明确缺结构：跳 1；
5. all 缺答：跳 both/1；
6. 都未触发：advance。

## 7. 目标路线如何回答用户问题

路线结束不是“流程跑完”，而是产出 dgtf.route_answer_contract.v1：

    {
      "user_question": "...",
      "route_policy": "dialectic",
      "route_start": "descend|ascend",
      "route_end": "all",
      "answer_must_include": ["整合后的回答", "保留的张力/未判定", "残余风险", "证伪条件"],
      "must_not": ["只报告流程完成", "把质量分当作用户问题已解决", "隐藏未判定"],
      "end_rule": "all 是终点：整合不是清空 leftover"
    }

回答用户的验收：

- 是否直接回应用户问题，而不是只报告“已完成”；
- 是否保留 0/未知/不可判定；
- 是否保留 & 张力，而不是强行消解；
- 是否记录 all 是 closure 还是 reconstruction；
- 是否给出证伪条件/反例；
- 是否说明残余风险与仍需证据。

## 8. 当前实现位置

- 契约纯函数：dgtf_engine/dgtf_v2/visit_contract.py
- 引擎写入 trace：Meta-DGTF-V2.3.1.py 的 _run_layer
- 单元测试：scripts/test_visit_contract.py
- dry trace 证据：docs/visit_contract_dry_latest.json
- 审计：gate visit_contract_dry，App 读数台 diagnostics/route 可读。

## 9. 边界

- 契约是“访问与回答的约束”，不是“答案一定正确”；
- dry 已证明契约进入 trace；
- 真实云仍需验证契约跳到真实小目标后的效果；
- 哲学目标仍未完成，不能把工程契约当“道”的证明。
