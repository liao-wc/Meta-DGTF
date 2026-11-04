# -*- coding: utf-8 -*-
"""DGTF 宪章 v0.1（可加载、只读）。

哲学原框架是最高引用：
  1/ing...0..1..1...10&...0
  0/ing...1..1..1...10&...1
  1/ing...0/ing...1/ing...1...(all)

本模块只做“解释/映射”，不改写三条公式与符号定义。
"""
from __future__ import annotations

import hashlib
import json

CHARTER_VERSION = "0.1"

#: 符号 → 工程状态（只映射，不声称等价）
SYMBOLS = {
    "0": {
        "name": "空无/未知/潜能/留白",
        "engineering_states": ["undecidable", "unverified", "unmeasured",
                               "needs_evidence", "boundary", "empty_pool",
                               "uncovered_aspect"],
        "forbidden": ["treat_all_zero_as_failure"],
    },
    "1": {
        "name": "确定/存在/结构/肯定",
        "engineering_states": ["answer_ready", "process_ready", "verified",
                               "decision", "action", "manifest", "provenance"],
        "forbidden": ["claim_verified_is_truth"],
    },
    "ing": {
        "name": "进行态/过程/生成/变化",
        "engineering_states": ["spiral_rounds", "self_check", "probe",
                               "adjudicate", "re_anchor", "paused", "pending"],
        "forbidden": ["reduce_ing_to_round_count"],
    },
    "/": {
        "name": "进入转化",
        "engineering_states": ["route_closure", "layer_transition",
                               "task_state_transition", "proposal_transition"],
        "forbidden": ["skip_transition_trace"],
    },
    "...": {
        "name": "递归展开与未完成",
        "engineering_states": ["recursive_rounds", "partial", "paused",
                               "pending", "resume_checkpoint", "unfinished"],
        "forbidden": ["force_completion"],
    },
    "&": {
        "name": "矛盾并存/张力共存",
        "engineering_states": ["both_threads", "duel_suspensions",
                               "residual_risks", "unresolved_tensions",
                               "adjudications"],
        "forbidden": ["force_resolve_all_tensions"],
    },
    "(all)": {
        "name": "全息整合/整体收敛",
        "engineering_states": ["meta_closure", "provenance", "actions",
                               "not_do", "decision", "crystallize"],
        "forbidden": ["treat_leftover_zero_as_all"],
    },
    "dao": {
        "name": "驱动过程的力量（不可完全形式化）",
        "engineering_states": ["human_review", "dao_audit", "metric_revision",
                               "goal_rewrite", "model_rollback"],
        "forbidden": ["dao_score", "claim_system_has_dao"],
    },
}

#: 宪章级规则；工程可以换，规则不能换。
CHARTER_RULES = [
    {"id": "R1", "text": "0 不得被无条件判为失败"},
    {"id": "R2", "text": "& 不得被强制全部消解"},
    {"id": "R3", "text": "all 不得被等同于清空 leftover"},
    {"id": "R4", "text": "ing 不得被简化为圈数"},
    {"id": "R5", "text": "任何质量分不得冒充真理"},
    {"id": "R6", "text": "模型必须允许被证伪"},
    {"id": "R7", "text": "“道”不得被写成可优化分数"},
    {"id": "R8", "text": "工程版本可替换，原框架不可改写"},
]


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def charter_payload() -> dict:
    return {"version": CHARTER_VERSION, "symbols": SYMBOLS,
            "rules": CHARTER_RULES}


def charter_hash() -> str:
    return hashlib.sha256(canonical_json(charter_payload()).encode("utf-8")).hexdigest()


def load() -> dict:
    return {"version": CHARTER_VERSION, "hash": charter_hash(),
            "symbols": SYMBOLS, "rules": CHARTER_RULES}

