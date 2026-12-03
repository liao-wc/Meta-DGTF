# -*- coding: utf-8 -*-
"""Compose a user-facing answer from DGTF layer artifacts (no new facts)."""
from __future__ import annotations


def compose_answer(closure=None, answers=None, synthesis: str = "") -> str:
    closure = dict(closure or {})
    answers = list(answers or [])
    parts = []
    texts = []
    for a in answers:
        if isinstance(a, dict):
            t = str(a.get("answer") or "").strip()
            if t and t not in texts:
                texts.append(t)
    if texts:
        parts.append("研究结论：" + "；".join(x[:1200] for x in texts[:4]))
    if str(synthesis or "").strip():
        parts.append("辩证综合：" + str(synthesis).strip()[:3000])
    dec = str(closure.get("decision") or "").strip()
    if dec:
        parts.append("最终决策：" + dec)
    if not parts:
        return str(closure.get("decision") or "")
    return "\n\n".join(parts)
