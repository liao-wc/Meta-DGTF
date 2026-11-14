#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression: early_solve answer injection must recompute answer_gates."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "dgtf_engine" / "dgtf_v2" / "engine" / "Meta-DGTF-V2.4.1.py"
sys.path.insert(0, str(ROOT / "dgtf_engine"))


def main():
    spec = importlib.util.spec_from_file_location("meta_dgtf_v241_test", ENGINE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["meta_dgtf_v241_test"] = mod
    spec.loader.exec_module(mod)
    dummy = mod.MetaDGTF.__new__(mod.MetaDGTF)
    dummy._early_solve_diagnostics = []
    dummy._early_solve_payload = {
        "answer_summary": {
            "question_type": "fact",
            "answer": "2026年11月中国疾控提示关注流感、诺如病毒胃肠炎、蚊媒传染病、埃博拉、猴痘、人感染禽流感及一氧化碳中毒。",
            "answer_ready": False,
            "raw_answer_ready": True,
            "answer_quality": "unverified",
            "answer_ready_reason": "early solve strict",
            "official_evidence_ids": ["E1"],
        },
        "answer_source": "early_solve",
        "answer_status": "early_solved_unverified",
        "early_solved_layer": "test",
    }
    packed = {"question": "2026年11月中国疾控健康防护提示重点关注哪些疾病？",
              "quality": {}, "answer_summary": {}}
    out = dummy._apply_early_solve_payload(packed)
    q = out.get("quality") or {}
    gates = q.get("answer_gates") or {}
    rel = (gates.get("relevance") or {}).get("verdict")
    ok = rel != "empty" and q.get("answer_gates_recomputed_at") == "early_solve"
    print(json.dumps({"ok": ok, "relevance": rel,
                      "recomputed": q.get("answer_gates_recomputed_at"),
                      "answer_chars": len(str((q.get("answer_summary") or {}).get("answer") or ""))},
                     ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
