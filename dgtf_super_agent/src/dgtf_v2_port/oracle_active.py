# -*- coding: utf-8 -*-
"""oracle 主动取证：低置信时先探针，而不是硬选。"""
from __future__ import annotations


def decide(votes: dict[str, float], threshold: float = 0.62) -> dict:
    if not votes:
        return {"need": "integration", "confidence": 0.0, "action": "probe"}
    need = max(votes, key=votes.get)
    total = sum(abs(v) for v in votes.values()) or 1.0
    conf = abs(votes[need]) / total
    return {"need": need, "confidence": round(conf, 3),
            "action": "probe" if conf < threshold else "select"}


def apply_probe(votes: dict[str, float], observed_need: str,
                weight: float = 1.6) -> dict:
    out = dict(votes or {})
    out[observed_need] = out.get(observed_need, 0.0) + float(weight)
    return out
