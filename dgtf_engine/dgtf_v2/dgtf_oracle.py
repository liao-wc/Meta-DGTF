# -*- coding: utf-8 -*-
"""dgtf_oracle：把 oracle 显化成可应用机制。

oracle 的真实需求来自问题/子目标；本模块用子问题列表构造需求信号，
再给出路线选择。它不是隐藏标签，而是引擎自身可生成、可验证的策略。
"""
import json
import os
from pathlib import Path
from typing import Any

from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
from dgtf_v2.subgoal import infer_from_pack


class DGTFOracle:
    def __init__(self, state_path: str | None = None):
        self.calls = 0
        self.agreements = 0
        self.state_path = Path(state_path or os.environ.get(
            "DGTF_ORACLE_STATE") or "outputs/_oracle_calibration_state.json")
        self._cal = None

    def _calibrator(self):
        if self._cal is None:
            from dgtf_v2.oracle_calibration import SourceCalibrator
            cal = SourceCalibrator(("question", "decidability", "runtime"))
            try:
                if self.state_path.is_file():
                    cal.load_snapshot(json.loads(self.state_path.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                pass
            self._cal = cal
        return self._cal

    def _source_hints(self, pack: dict) -> dict[str, str]:
        try:
            from dgtf_v2.oracle_sources import fuse_oracle_sources
            f = fuse_oracle_sources(pack)
            _map = {"problem_subgoals": "question", "decidability": "decidability",
                    "runtime_state": "runtime"}
            return {_map.get(str(x.get("source")), str(x.get("source"))): str(x.get("need"))
                    for x in (f.get("sources") or [])
                    if isinstance(x, dict) and x.get("source")}
        except Exception:  # noqa: BLE001
            return {}

    def infer(self, pack: dict) -> dict[str, Any]:
        return infer_from_pack(pack)

    def infer_fused(self, pack: dict) -> dict[str, Any]:
        try:
            from dgtf_v2.oracle_sources import fuse_oracle_sources
            base = fuse_oracle_sources(pack)
            cal = self._calibrator()
            hints = self._source_hints(pack)
            if hints and min(cal.total.get(s, 0) for s in hints) >= 3:
                need = cal.fuse(hints)
                votes = {}
                w = cal.weights()
                for src, n in hints.items():
                    votes[n] = votes.get(n, 0.0) + w.get(src, 1.0)
                total = sum(votes.values()) or 1.0
                base = dict(base)
                base.update({"need": need,
                             "confidence": round(votes.get(need, 0.0) / total, 3),
                             "online_weights": w})
            return base
        except Exception:  # noqa: BLE001
            return self.infer(pack)

    def choose_fused(self, pack: dict, candidates: list[dict] | None = None) -> dict[str, Any]:
        """按可靠性校准来源融合选路；与单源 choose 并存，默认不切换。"""
        self.calls += 1
        sg = self.infer_fused(pack)
        cands = list(candidates or DEFAULT_CANDIDATES)
        family = "dialectic" if sg.get("need") in ("integration", "complete") else ("descend" if sg.get("need") == "unknown" else "ascend")
        matching = [c for c in cands if str(c.get("route") or "").startswith(family)]
        pick = matching[0] if matching else cands[0]
        return {"schema": "dgtf.oracle_choice.v1", "route": pick["route"],
                "family": family, "subgoal": sg,
                "confidence": sg.get("confidence", 0.0),
                "basis": "calibrated source fusion → need → family"}

    def observe_result(self, result: dict, label_need: str | None = None) -> dict[str, Any]:
        """收敛结果作为弱反馈：按最终成功 need 更新来源权重。"""
        sd = (result or {}).get("solve_decision") or {}
        if not (sd.get("converge_stop") or sd.get("solve_stop")):
            return {"updated": False, "reason": "not_converged"}
        op = (result or {}).get("oracle_panel") or {}
        target = label_need or ((op.get("subgoal") or {}).get("need"))
        if not target:
            return {"updated": False, "reason": "no_target"}
        hints = self._source_hints(result)
        cal = self._calibrator()
        for src, need in hints.items():
            cal.observe(src, need, target)
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(cal.snapshot(), ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        return {"updated": True, "target": target, "weights": cal.weights(), "n": dict(cal.total)}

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

    def choose_jump(self, pack: dict) -> dict[str, Any]:
        """把 oracle 用于中间状态跳转：总问题/子目标→目标层/策略。"""
        sg = self.infer(pack)
        need = str(sg.get("need") or "integration")
        g = (pack.get("layer_scheduler") or {}).get("goal") or {}
        executed = set((g.get("traversed") or []))
        for tr in ((pack.get("layer_scheduler") or {}).get("trace") or []):
            if isinstance(tr, dict) and tr.get("action") == "executed":
                executed.add(str(tr.get("layer")))
        pref = {"unknown": "0", "construct": "1",
                "integration": "both", "complete": "all"}.get(need, "both")
        order = [pref] + [x for x in ("0", "1", "both", "all") if x != pref]
        target = next((x for x in order if x not in executed), "")
        policy = {"unknown": "descend", "construct": "ascend",
                  "integration": "dialectic", "complete": "dialectic"}.get(need, "dialectic")
        return {"schema": "dgtf.oracle_jump.v1", "need": need,
                "layer": target, "policy": policy,
                "why": "dgtf_oracle：%s→%s" % (need, target or "已覆盖"),
                "basis": sg}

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
