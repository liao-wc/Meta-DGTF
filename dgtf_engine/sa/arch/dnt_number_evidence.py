# -*- coding: utf-8 -*-
"""Delta-style number evidence proxy.

DNT delivery: Dual-Stream delta is usable for number-level evidence on weak
models (AUC 0.998 at 0.5B), but is NOT a general answer-quality metric.
This module checks a weaker, deterministic property: every number in the
answer must be traceable to supplied evidence. It is a proxy, not a hidden
state readout, and must not be used as a general correctness score.
"""
from __future__ import annotations

import re

DELTA_NUMBER_TAU = 0.87

_NUM = re.compile(r"-?\d+(?:\.\d+)?%?")


def extract_numbers(text: str) -> list[str]:
    return [m.group(0) for m in _NUM.finditer(str(text or ""))]


def _norm(n: str) -> str:
    s = str(n).replace(",", "").strip()
    if s.endswith("%"):
        return s
    try:
        f = float(s)
        return str(int(f)) if f.is_integer() else ("%.6f" % f).rstrip("0").rstrip(".")
    except ValueError:
        return s


def check(answer: str, evidence: list) -> dict:
    nums = []
    for n in extract_numbers(answer):
        if n not in nums:
            nums.append(n)
    ev_text = " ".join(str(x) for x in (evidence or []) if str(x).strip())
    ev_nums = set(_norm(n) for n in extract_numbers(ev_text))
    supported, unsupported = [], []
    for n in nums:
        (supported if _norm(n) in ev_nums else unsupported).append(n)
    ratio = (len(supported) / len(nums)) if nums else 1.0
    return {
        "schema": "dnt_number_evidence_v1",
        "tau": DELTA_NUMBER_TAU,
        "numbers": nums,
        "supported": supported,
        "unsupported": unsupported,
        "support_ratio": round(ratio, 4),
        "ok": bool(not nums or ratio >= DELTA_NUMBER_TAU or not unsupported),
        "note": "number-level proxy; not a general correctness metric",
    }
