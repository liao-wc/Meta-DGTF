# -*- coding: utf-8 -*-
"""dgtf_oracle：把 oracle 显化成可应用机制。

oracle 的真实需求来自问题/子目标；本模块用子问题列表构造需求信号，
再给出路线选择。它不是隐藏标签，而是引擎自身可生成、可验证的策略。
"""
from typing import Any

from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
from dgtf_v2.subgoal import infer_from_pack


class DGTFOracle:
    def __init__(self):
        self.calls = 0
        self.agreements = 0

    def infer(self, pack: dict) -> dict[str, Any]:
        return infer_from_pack(pack)

    def choose(self, pack: dict, candidates: list[dict] | None = None) -> dict[str, Any]:
        self.calls += 1
        cands = list(candidates or DEFAULT_CANDIDATES)
        sg = self.infer(pack)
        family = str(sg.get("route_family") or "dialectic")
        matching = [c for c in cands if str(c.get("route") or "").startswith(family)]
        pick = matching[0] if matching else cands[0]
        # 同族内用状态选方向：答案多→ascend，未知多→descend。
        st = ((pack.get("layer_scheduler") or {}).get("state") or {})
        if family == "dialectic" and len(matching) > 1:
            ans = float(st.get("answers1") or 0)
            unk = float(st.get("unknown_n") or 0)
            want = "dialectic_ascend" if ans > unk else "dialectic_descend"
            pick = next((c for c in matching if c.get("route") == want), pick)
        votes = sg.get("vote_weights") or {}
        dominant = max(votes.values()) if votes else 1.0
        conf = round(dominant / max(1.0, sum(votes.values())), 3)
        return {"schema": "dgtf.oracle_choice.v1", "route": pick["route"],
                "family": family, "subgoal": sg, "confidence": conf,
                "basis": "problem/sub_questions → need → family → state direction"}

    def verify(self, expected_route: str, pack: dict) -> dict[str, Any]:
        got = self.choose(pack)["route"]
        ok = str(got) == str(expected_route)
        fam = "dialectic" if str(expected_route).startswith("dialectic") else str(expected_route)
        fam_ok = str(got).startswith(fam)
        if ok or fam_ok:
            self.agreements += 1
        return {"schema": "dgtf.oracle_verify.v1", "expected": expected_route,
                "got": got, "agree": ok, "family": fam,
                "family_agree": fam_ok, "calls": self.calls,
                "agreements": self.agreements}
