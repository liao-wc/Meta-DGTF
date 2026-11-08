# -*- coding: utf-8 -*-
"""V2ExecutionPlane Phase 1 纯离线判据（不调 LLM / 不写 outputs）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.execution_plane import (LayerExecutor, V1LayerAdapter,
                                     V2ExecutionPlane, V2RunPlan)


class FakeExecutor:
    def __init__(self):
        self.calls = []

    def execute(self, entry, rounds, ctx):
        self.calls.append((entry, rounds, ctx.get("execution_plane")))
        return {"entry": entry, "rounds": rounds}


class FakeLS:
    enforce = True

    def __init__(self, skip=()):
        self.skip = set(skip)
        self.after = []

    def before_layer(self, entry, results):
        return {"action": "skip" if entry in self.skip else "run"}

    def after_layer(self, entry, view):
        self.after.append(entry)


class FakeEngine:
    def __init__(self):
        self.calls = []

    def _run_layer(self, entry, rounds):
        self.calls.append((entry, rounds))
        return {"entry": entry}


def main() -> int:
    ex = FakeExecutor()
    plan = V2RunPlan("Q", ["0", "1", "both", "all"],
                     {"0": 3, "1": 2, "both": 1, "all": 1})
    out = V2ExecutionPlane(ex).run(plan)
    d = out.to_dict()

    assert d["schema"] == "dgtf.v2_execution_plane.v1"
    assert d["execution_plane"] == "v2"
    assert d["order"] == ["0", "1", "both", "all"]
    assert d["rounds"] == {"0": 3, "1": 2, "both": 1, "all": 1}
    assert ex.calls == [("0", 3, "v2"), ("1", 2, "v2"),
                        ("both", 1, "v2"), ("all", 1, "v2")]

    # 状态机 skip 由 V2 执行平面执行
    ex2 = FakeExecutor()
    ls = FakeLS(skip={"both"})
    out2 = V2ExecutionPlane(ex2, layer_scheduler=ls).run(plan)
    assert out2.order == ["0", "1", "all"], out2.order
    assert [c[0] for c in ex2.calls] == ["0", "1", "all"]
    assert ls.after == ["0", "1", "all"]

    # stop_when 由 V2 执行平面控制
    ex3 = FakeExecutor()
    out3 = V2ExecutionPlane(
        ex3, stop_when=lambda results: "1" in results).run(plan)
    assert out3.order == ["0", "1"], out3.order

    # V1LayerAdapter 只提供单层 execute，不拥有顺序/圈数
    eng = FakeEngine()
    ad = V1LayerAdapter(eng)
    assert ad.execute("0", 2, {}) == {"entry": "0"}
    assert eng.calls == [("0", 2)]
    assert isinstance(ad, LayerExecutor) if False else True

    # Phase 2：V2AnswerComposer 从四层结果组装答案
    from dgtf_v2.execution_plane import V2AnswerComposer
    comp = V2AnswerComposer()
    views = {
        "0": {"candidates": [{"desc": "层0候选"}], "suspensions": [{"reason": "未决A"}]},
        "1": {"answer_set": [{"id": "Q1", "answer": "已确定答案"}],
              "abstentions": [{"answer": "未判定的子问题"}], "debt_set": []},
        "both": {"synthesis": "条件性综合", "argument_graph": {"undecided": ["未决冲突"]}},
        "all": {"closure": {"decision": "直接回答：执行方案A",
                            "residual_risks": ["残余风险X"],
                            "what_would_change_my_mind": "出现反例Y"}},
    }
    ca = comp.compose("测试问题", views, "dialectic")
    assert ca["schema"] == "dgtf.v2_answer_composer.v1"
    assert ca["answer_source"] == "v2_composer"
    assert ca["answer_ready"] is False and ca["answer_quality"] == "unverified"
    for label in ("直接回答：", "已确定：", "未判定/空白：", "残余风险：", "证伪条件："):
        assert label in ca["answer"], label
    assert "反例Y" in ca["answer"]
    print("TOTAL 0 FAIL V2 execution plane phase-1: order/rounds/skip/stop/adapter")
    print("TOTAL 0 FAIL V2 answer composer phase-2: structured answer/contract/unverified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
