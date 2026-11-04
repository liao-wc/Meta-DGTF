# -*- coding: utf-8 -*-
"""DAO→EML 行为 A/B（确定性模拟，不跑引擎/不调云）。

目的：证明道审候选若被 EML 应用，会改变下一次的层圈数/思考环节；
不是“真实引擎已改变行为”的证明——C42 仍 partial。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))

from dgtf_v2.dao_feedback import candidates as dao_candidates  # noqa: E402


def _pack():
    return {"id": "ab-synth",
            "views": {"both": {"entered": True,
                               "threads": [{"desc": "t1"}],
                               "adjudications": []}},
            "all_closure": {"decision": "done", "actions": [{"a": 1}],
                            "residual_risks": [], "not_do": []},
            "quality": {"answer_ready": False, "answer_ready_reason": ""}}


def apply_actions(cands: list, base: dict | None = None) -> dict:
    rounds = dict((base or {}).get("rounds") or {"0": 1, "1": 1, "both": 1, "all": 1})
    stages = list((base or {}).get("thinking_stages") or [])
    for c in cands:
        a = c.get("action") or {}
        k = a.get("key")
        if k == "rounds_delta":
            layer = str(a.get("layer") or "")
            rounds[layer] = rounds.get(layer, 1) + int(a.get("delta") or 1)
        elif k == "thinking_hint":
            for s in a.get("stages") or []:
                if s not in stages:
                    stages.append(s)
    return {"rounds": rounds, "thinking_stages": stages}


def main() -> int:
    p = _pack()
    base = {"rounds": {"0": 1, "1": 1, "both": 1, "all": 1},
            "thinking_stages": []}
    dc = dao_candidates(p)
    with_dao = apply_actions(dc, base)
    without = json.loads(json.dumps(base))
    diff = {
        "rounds": {k: with_dao["rounds"].get(k, 1) - without["rounds"].get(k, 1)
                   for k in set(with_dao["rounds"]) | set(without["rounds"])},
        "thinking_stages_added": [s for s in with_dao["thinking_stages"]
                                  if s not in without["thinking_stages"]],
    }
    changed = any(v != 0 for v in diff["rounds"].values()) or bool(diff["thinking_stages_added"])
    out = {"schema": "dgtf.dao_eml_ab.v0", "changed": changed,
           "dao_candidates_n": len(dc),
           "baseline": without, "with_dao": with_dao, "diff": diff,
           "note": "确定性模拟；真实引擎行为 A/B 未做，C42 仍 partial"}
    pth = ROOT / "docs" / "dao_eml_ab_latest.json"
    pth.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if changed and len(dc) == 3 else 1


if __name__ == "__main__":
    raise SystemExit(main())

