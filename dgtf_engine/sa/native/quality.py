# -*- coding: utf-8 -*-
"""Deterministic quality rubric for native runs and historical packs.

Not a truth judge: scores presence/completeness/contract/evidence honesty.
"""
from __future__ import annotations

import re

PROCESS = ("我先", "我将", "正在", "接下来", "先读取", "先调用")
PLACEHOLDER = re.compile(r"^(?:演练|dry-run|fallback|mission)[^\n]{0,80}(?:完成|done|ok)$",
                         re.IGNORECASE)


def _answer(snapshot: dict) -> str:
    return str((snapshot or {}).get("answer") or "")


def _closure(snapshot: dict) -> dict:
    return dict((snapshot or {}).get("closure") or {})


def _has_process(text: str) -> bool:
    return any(m in str(text or "") for m in PROCESS)


def _is_placeholder(text: str) -> bool:
    return bool(PLACEHOLDER.match(str(text or "").strip()))


def score_native(snapshot: dict) -> dict:
    s = dict(snapshot or {})
    ans = _answer(s)
    closure = _closure(s)
    results = dict(s.get("results") or {})
    checks = {}
    pts = 0

    checks["answer_present"] = bool(ans.strip())
    pts += 15 if checks["answer_present"] else 0

    checks["answer_chars_80"] = len(ans.strip()) >= 80
    pts += 10 if checks["answer_chars_80"] else (5 if len(ans.strip()) >= 20 else 0)

    need = ("decision", "actions", "not_do", "residual_risks", "provenance")
    checks["closure_complete"] = all(closure.get(k) for k in need)
    pts += 25 if checks["closure_complete"] else 0

    checks["layers_present"] = all(k in results for k in ("0", "1", "both", "all"))
    pts += 10 if checks["layers_present"] else 0

    contracts_ok = 0
    for row in results.values():
        if isinstance(row, dict) and dict(row.get("artifacts") or {}):
            contracts_ok += 1
    checks["contract_artifacts"] = contracts_ok
    pts += min(10, contracts_ok * 3)

    cites = set()
    for row in results.values():
        if isinstance(row, dict):
            art = dict(row.get("artifacts") or {})
            for c in (art.get("citations") or []):
                cites.add(str(c))
            for p in (art.get("provenance") or []):
                cites.add(str(p))
    checks["evidence_n"] = len(cites)
    pts += 10 if len(cites) >= 2 else (5 if cites else 0)

    checks["not_process"] = bool(ans.strip()) and not _has_process(ans) and not _is_placeholder(ans)
    pts += 10 if checks["not_process"] else 0

    checks["frames_root_done"] = bool((s.get("frames") or {}).get("root_done"))
    pts += 5 if checks["frames_root_done"] else 0

    checks["no_contract_error"] = str(s.get("status") or "") in ("done", "partial")
    pts += 5 if checks["no_contract_error"] else 0

    score = max(0, min(100, int(round(pts))))
    grade = "A" if score >= 85 else ("B" if score >= 70 else ("C" if score >= 50 else "D"))
    return {"schema": "meta_dgtf.native.quality.v1", "score": score,
            "grade": grade, "checks": checks,
            "note": "确定性评分：只评出现/完整/契约/证据/诚实，不是真值"}


def score_pack(pack: dict) -> dict:
    d = dict(pack or {})
    ans = dict(d.get("answer_summary") or {})
    a = str(ans.get("answer") or "")
    checks = {}
    pts = 0
    checks["answer_present"] = bool(a.strip())
    pts += 15 if checks["answer_present"] else 0
    checks["answer_chars_80"] = len(a.strip()) >= 80
    pts += 10 if checks["answer_chars_80"] else (5 if len(a.strip()) >= 20 else 0)
    checks["answer_ready"] = bool(ans.get("answer_ready"))
    pts += 20 if checks["answer_ready"] else 0
    closure = dict(d.get("all_closure") or {})
    need = ("decision", "actions", "not_do", "residual_risks", "provenance")
    checks["closure_complete"] = all(closure.get(k) for k in need)
    pts += 20 if checks["closure_complete"] else 0
    ls = dict(d.get("layer_scheduler") or {})
    checks["layers_executed"] = len(ls.get("executed_layers") or [])
    pts += min(15, checks["layers_executed"] * 4)
    ev = list((ans.get("evidence_ids") or []) + (ans.get("official_evidence_ids") or []))
    checks["evidence_n"] = len(ev)
    pts += 10 if len(ev) >= 2 else (5 if ev else 0)
    checks["answer_quality"] = str(ans.get("answer_quality") or "")
    pts += 5 if checks["answer_quality"] == "verified" else 0
    score = max(0, min(100, int(round(pts))))
    grade = "A" if score >= 85 else ("B" if score >= 70 else ("C" if score >= 50 else "D"))
    return {"schema": "meta_dgtf.native.quality.pack.v1", "score": score,
            "grade": grade, "checks": checks,
            "note": "生产包确定性评分；answer_ready/closure/evidence 口径与 native 不同"}
