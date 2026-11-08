# -*- coding: utf-8 -*-
"""Composer 去重/张力判据（离线）。"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.execution_plane import V2AnswerComposer


def main() -> int:
    views = {
        "0": {"candidates": [{"desc": "候选A"}],
              "suspensions": [{"reason": "未决A"}, {"reason": "未决A"}]},
        "1": {"answer_set": [{"id": "Q1", "answer": "同一答案"}],
              "abstentions": [{"answer": "未决B"}, {"answer": "未决B"}]},
        "both": {"synthesis": "同一答案",
                 "tension_set": [{"claim_a": "结构A", "claim_b": "结构B"},
                                 {"claim_a": "结构A", "claim_b": "结构B"}]},
        "all": {"closure": {"decision": "同一答案",
                            "residual_risks": ["风险X", "风险X"],
                            "what_would_change_my_mind": "反例Y"}},
    }
    c = V2AnswerComposer().compose("Q", views, "dialectic")
    assert "同一答案" in c["direct_answer"]
    assert "与直接回答一致，不重复" in c["answer"]
    assert c["answer"].count("同一答案") == 1, c["answer"]
    assert c["answer"].count("未决A") == 1
    assert c["answer"].count("未决B") == 1
    assert any("结构A" in t and "结构B" in t for t in c["tensions"])
    assert c["answer"].count("风险X") == 1
    assert "反例Y" in c["answer"]
    assert c["answer_quality"] == "unverified"
    print("TOTAL 0 FAIL composer: direct/integrated dedup, tension extraction, unknown/residual dedup")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
