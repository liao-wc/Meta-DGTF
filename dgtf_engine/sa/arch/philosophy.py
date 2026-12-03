# -*- coding: utf-8 -*-
"""L0 哲学层：道不可完全符号化，模型只是可道之道。

本层不生产答案，只提供三个东西：
1. 运行原则（给 agent 的 instructions）；
2. 答案约束（允许未知、不允许把不确定说成确定）；
3. 审计/外部验证共用的“诚实”判据。
"""
from __future__ import annotations

PRINCIPLES = (
    "道不可完全符号化；当前模型/调度只是可道之道，不是道本身。",
    "允许 0（未知/留白）与 ing（进行中）；不强行把未生说成已生。",
    "1 是显形结构；结构必须能被证据、审计或人工签署复核。",
    "& 表示矛盾并存；对撞层保留败方与悬置，不强行消解。",
    "all 只做全息整合与闭合，不改写前层产物。",
    "答案可验证、可回溯、不过度断言；不确定处明确写未生/待证。",
)

UNKNOWN_MARKERS = ("未生", "待证", "不确定", "无法确认", "没有证据",
                   "证据不足", "未验证", "未知", "暂不能确定")

SOUL_VERSION = "dgtf-arch-11-v1"


def system_rules() -> str:
    """只含原则，不含任务（任务由调用方单独拼，避免重复）。"""
    body = "\n".join("- " + x for x in PRINCIPLES)
    return "【DGTF 完整架构 · L0 哲学层】\n" + body


def instructions(task: str = "") -> str:
    """给四层 agent 的系统提示（L0 只加原则，不替任务下结论）。"""
    return system_rules() + "\n\n任务：\n" + str(task or "")[:4000]


def constrain(answer: str) -> str:
    """L0 对答案的最小约束：保留原文，不额外改写（改写由 L6 负责）。"""
    return str(answer or "")


def has_uncertainty(text: str) -> bool:
    t = str(text or "")
    return any(m in t for m in UNKNOWN_MARKERS)


def honesty_ok(answer: str, evidence_n: int = 0, claims: bool = False) -> bool:
    """有主张却完全无证据时，不判“确定”。调用方决定 pass/warn。"""
    text = str(answer or "").strip()
    if not text:
        return False
    if claims and int(evidence_n or 0) <= 0 and not has_uncertainty(text):
        return False
    return True