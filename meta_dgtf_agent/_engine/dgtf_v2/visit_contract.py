# -*- coding: utf-8 -*-
"""DGTF 访问契约：目标路线中的每次层/policy 跳转要完成什么，何时继续/回跳/返回。

本模块是纯函数，不调用引擎、不调用 API。它把“状态机跳转”从无说明的跳转
变成可审计的 visit contract：
  - 本次访问属于哪条目标路线；
  - 本次访问要解决的小目标；
  - 该层/该 policy 必须提供哪些输出；
  - 满足什么算完成；
  - 未满足时允许跳到哪一层/哪个 policy；
  - 目标路线最终如何回答用户问题。
"""
from __future__ import annotations
from typing import Any

LAYERS = ("0", "1", "both", "all")
POLICIES = ("descend", "ascend", "dialectic")

# 每层的职责：不是“跑圈”，而是交付某种证据/结构。
LAYER_SPEC = {
    "0": {
        "name": "修行/留白",
        "goal": "识别未知、未判定、证据缺口与不可判定边界，保留诚实的 0",
        "needs": ["unknown_kinds", "boundary", "falsifiers", "retained_zero"],
        "done_when": ["至少一类未知被命名", "给出边界/不可判定理由"],
        "done_signals": ["unknown_kinds", "boundary"],
        "jump_rules": {
            "no_unknown": "1",
            "needs_structure": "1",
            "contradiction": "both",
            "unknown_retained": "return_or_next",
        },
    },
    "1": {
        "name": "研究/结构",
        "goal": "把问题拆成可检验命题/子问题，给出证据链或明确证据缺口",
        "needs": ["subquestions", "claims", "evidence", "decidability"],
        "done_when": ["至少一个可检验命题或子问题", "证据/缺口二选一明确"],
        "done_signals": ["claims", "decidability"],
        "jump_rules": {
            "missing_evidence": "0",
            "contradiction": "both",
            "structure_ready": "advance",
            "over_closure": "both",
        },
    },
    "both": {
        "name": "对撞/张力",
        "goal": "让冲突并置，保留未裁决张力，并尝试生成第三候选/悬置",
        "needs": ["tensions", "third_candidate", "suspensions", "premature_closures"],
        "done_when": ["至少一条张力被保留或裁决理由成立", "记录是否过早闭合"],
        "done_signals": ["tensions"],
        "jump_rules": {
            "no_tension": "1",
            "tension_resolved": "advance",
            "premature_closure": "0",
            "needs_evidence": "1",
        },
    },
    "all": {
        "name": "元层/全息整合",
        "goal": "把四层结果整合成对用户问题的回答，保留残余风险/未判定，并标注重构还是闭合",
        "needs": ["answer", "decision", "integration_mode", "residual_risks", "provenance", "falsifiers"],
        "done_when": ["回答直接回应用户问题", "残余风险/边界被记录", "区分 closure/reconstruction"],
        "done_signals": ["answer", "residual_risks"],
        "jump_rules": {
            "missing_answer": "both",
            "missing_evidence": "1",
            "unresolved_tension": "both",
            "cannot_integrate": "both",
            "done": "complete",
        },
    },
}

POLICY_SPEC = {
    "descend": {
        "start": "1",
        "end": "0",
        "goal": "从确定出发，主动进入未知，最终把不能确定的部分带回 0",
        "needs": ["certainty_to_unknown", "what_breaks", "residual_0"],
        "answer_must_include": ["已经确定的部分", "被打破/不能确定的部分", "退回 0 的残余问题", "证伪条件"],
        "end_rule": "0 是终点：必须保留未知，不得假装全部确定",
    },
    "ascend": {
        "start": "0",
        "end": "1",
        "goal": "从空无/潜能出发，逐步构造可检验的结构、证据或行动",
        "needs": ["empty_potential", "construction_path", "testable_1"],
        "answer_must_include": ["从 0 构造出的结构", "证据/可检验动作", "仍然空白的部分", "证伪条件"],
        "end_rule": "1 是终点：必须交付结构或明确证据缺口，不得用叙事代替结构",
    },
    "dialectic": {
        "start": "descend|ascend",
        "end": "all",
        "goal": "让确定与未知交替生成，最后整合为 all，并保留张力与未判定",
        "needs": ["prefix_contrast", "tension_preserved", "all_integration"],
        "answer_must_include": ["整合后的回答", "保留的张力/未判定", "残余风险", "证伪条件"],
        "end_rule": "all 是终点：整合不是清空 leftover，而是让整体重新显现",
    },
}

_JUMP_RULE_LAYER = {
    "0": "no_unknown", "1": "missing_evidence", "both": "no_tension", "all": "missing_answer",
}

def _uniq(seq):
    out = []
    for x in seq:
        if x not in out:
            out.append(x)
    return out

def make_visit_contract(question: str, policy: str, layer: str,
                        why: str = "", parent_route: str = "",
                        subgoal: bool = False,
                        layer_policy: str = "") -> dict[str, Any]:
    """生成一次访问契约。默认 max_rounds=1；带小目标时允许 3 圈内自适应。

    ★ V2.4.1：支持**层级 policy**。
      - policy（route_policy）仍是整条遍历契约，起点/终点/回答契约不变；
      - layer_policy 只决定本次访问的局部契约（局部目标与 needs），
        不改变 route_end、入口顺序或全局 policy；
      - 未传 layer_policy 时逐字回退旧行为。
    """
    if policy not in POLICY_SPEC:
        raise ValueError("unknown policy: %s" % policy)
    if layer not in LAYER_SPEC:
        raise ValueError("unknown layer: %s" % layer)
    lp = str(layer_policy or policy)
    if lp not in POLICY_SPEC:
        raise ValueError("unknown layer policy: %s" % lp)
    ls = LAYER_SPEC[layer]
    ps = POLICY_SPEC[policy]
    lps = POLICY_SPEC[lp]
    sub = str(why or "").strip()
    subgoal_text = (sub if sub else ls["goal"])
    return {
        "schema": "dgtf.visit_contract.v1",
        "user_question": str(question or ""),
        # 整条遍历契约：入口 policy 不变，route_end/allowed_next 仍由它决定。
        "route_policy": policy,
        "layer_policy": lp,
        "layer": layer,
        "layer_name": ls["name"],
        "parent_route": parent_route,
        "subgoal": subgoal_text,
        "route_goal": ps["goal"],
        "local_goal": lps["goal"],
        "local_needs": list(lps["needs"]),
        "needs": _uniq(list(ls["needs"]) + list(lps["needs"])),
        "done_when": list(ls["done_when"]),
        "done_signals": list(ls["done_signals"]),
        "max_rounds": 3 if subgoal else 1,
        "one_round_default": True,
        "jump_rules": dict(ls["jump_rules"]),
        "route_end": ps["end"],
        "route_end_rule": ps["end_rule"],
        "allowed_next": _allowed_next(layer, policy),
    }

def _allowed_next(layer: str, policy: str) -> list[str]:
    if layer == "all":
        return ["complete", "return_parent", "both"]
    if layer == "0":
        return ["1", "both", "return_parent"]
    if layer == "1":
        return ["0", "both", "advance", "return_parent"]
    if layer == "both":
        return ["0", "1", "all", "return_parent"]
    return ["return_parent"]

def route_answer_contract(policy: str, question: str) -> dict[str, Any]:
    """目标路线最终如何回答用户问题：不是“跑完流程”，而是交付可审计回答。"""
    if policy not in POLICY_SPEC:
        raise ValueError("unknown policy: %s" % policy)
    ps = POLICY_SPEC[policy]
    return {
        "schema": "dgtf.route_answer_contract.v1",
        "user_question": str(question or ""),
        "route_policy": policy,
        "route_start": ps["start"],
        "route_end": ps["end"],
        "route_goal": ps["goal"],
        "answer_must_include": list(ps["answer_must_include"]),
        "must_not": [
            "不得只报告流程已完成",
            "不得把质量分/门禁当作用户问题已解决",
            "不得隐藏未判定与残余风险",
        ],
        "falsifier_required": True,
        "falsifier_question": "在什么可观察条件下，这个回答会被推翻？",
        "end_rule": ps["end_rule"],
    }

GROUPS = {
    'descend': {
        '确定的部分': ['确定', '已知', '已证'],
        '被打破/失效的部分': ['打破', '失效', '不成立', '推翻'],
        '退回 0 的残余': ['未知', '留白', '未判定', '残余'],
        '证伪条件': ['证伪', '反例', '推翻'],
    },
    'ascend': {
        '构造出的结构': ['构造', '结构', '机制'],
        '证据/可检验动作': ['证据', '实验', '检验', '动作'],
        '仍然空白的部分': ['空白', '未知', '未测', '缺口'],
        '证伪条件': ['证伪', '反例', '推翻'],
    },
    'dialectic': {
        '整合后的回答': ['整合', '整体', '收束', '归纳'],
        '保留的张力/未判定': ['张力', '悬置', '未判定', '未知'],
        '残余风险': ['残余', '风险', '未交代'],
        '证伪条件': ['证伪', '反例', '推翻'],
    },
}


def audit_answer_text(policy: str, text: str) -> dict[str, Any]:
    """审计回答文本是否覆盖路线答案契约；不是判断答案真假。"""
    groups = GROUPS.get(policy) or GROUPS['dialectic']
    present, missing = {}, []
    for name, kws in groups.items():
        hit = next((k for k in kws if k in str(text or '')), '')
        present[name] = {'ok': bool(hit), 'hit': hit, 'keywords': kws}
        if not hit:
            missing.append(name)
    return {
        'schema': 'dgtf.answer_contract_audit.v1',
        'policy': policy,
        'groups': present,
        'coverage': round((len(groups) - len(missing)) / len(groups), 3),
        'missing': missing,
        'checked_chars': len(str(text or '')),
        'note': '契约覆盖审计；不证明答案真实/正确',
    }


def decide_next(contract: dict, observed: dict | None = None,
               context: dict | None = None) -> dict[str, Any]:
    """根据访问结果，给出状态机下一步建议；纯函数，方便审计/测试。

    context 可带 jump_count/max_jumps/last_target，用于防止同向跳转死循环。
    """
    obs = observed or {}
    ctx = context or {}
    status = str(obs.get("status") or "").strip()
    try:
        _jc = int(ctx.get("jump_count") or 0)
        _mj = max(1, int(ctx.get("max_jumps") or 8))
    except Exception:  # noqa: BLE001
        _jc, _mj = 0, 8
    if _jc >= _mj:
        return {"action": "advance", "target": "", "why": "跳转预算耗尽，强制沿路线前进"}
    jump_rules = contract.get("jump_rules") or {}
    if status == "done":
        return {"action": "advance", "why": "该访问目标已完成", "target": ""}
    if status in jump_rules:
        target = jump_rules[status]
        if target == "return_or_next":
            target = "return_parent"
        return {"action": "jump", "target": target, "why": "状态 %s 触发跳转" % status}
    if obs.get("tension_unresolved"):
        return {"action": "stay", "target": contract.get("layer"),
                "why": "张力未裁决，允许本次访问继续（受 max_rounds 限制）"}
    return {"action": "advance", "target": "", "why": "未触发跳转，按目标路线前进"}
