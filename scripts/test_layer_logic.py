# -*- coding: utf-8 -*-
"""V1 层内部逻辑移植判据：对偶判断 / 自省回流 / 读数。"""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.layer_logic import LayerLogic


class FakeLLM:
    def __init__(self):
        self.calls = 0

    def call(self, system, user, *args, **kwargs):
        self.calls += 1
        if "对偶判断者" in system:
            return json.dumps({"judgments": [
                {"idx": 1, "yin": "0", "yang": "1",
                 "attribute": "0", "position": "both",
                 "why_position": "两端读不同"}]})
        return json.dumps({"verdict": "warn", "issues": ["复述"],
                           "carry": ["下一圈别复述"], "next_focus": "换面"})


def main() -> int:
    llm = FakeLLM()
    logic = LayerLogic(llm)
    data = {"candidates": [{"desc": "候选A"}], "rendered": "R"}
    out = logic.run("0", data, {"question": "Q"}, 1, 1)
    assert out["_readings"]["candidates"] == 1
    assert out["_self_check"]["verdict"] == "warn"
    assert out["_carry"] == ["下一圈别复述"]
    assert out["_dual_judge"]["hit"] == 1
    assert out["amps"]
    assert llm.calls == 2
    print("TOTAL 0 FAIL layer logic: dual_judge / self_check / carry / readings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
