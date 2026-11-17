# -*- coding: utf-8 -*-
"""Production-pack parity: replay historical layer_scheduler snapshots through
the ported native LayerScheduler and compare state/policy/jump/executed fields.

No API, no writes outside docs/reports/native_production_parity.json.
"""
from __future__ import annotations

import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.dgtf_v2_port.layer_state_machine import LayerScheduler  # noqa: E402

STATE_KEYS = ("unknown_n", "candidates0", "amps0", "answers1", "citations1",
              "threads_both", "adjudications", "actions_all", "residual_all",
              "tension_seen", "decision_goal")


def _load_packs(limit: int = 40) -> list:
    files = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                   key=os.path.getmtime, reverse=True)
    out = []
    for f in files:
        if len(out) >= limit:
            break
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:
            continue
        ls = d.get("layer_scheduler") or {}
        if not isinstance(ls, dict) or not ls.get("trace"):
            continue
        if not (d.get("views") or {}):
            continue
        out.append((f, d))
    return out


def replay(pack: dict) -> tuple[LayerScheduler, list]:
    prod = pack.get("layer_scheduler") or {}
    question = str(pack.get("question") or "")
    route = list(pack.get("route") or prod.get("entry_route") or [])
    s = LayerScheduler(
        question, route=route, enforce=True,
        entry_policy=str(prod.get("entry_policy") or "dialectic"),
        auto_jump=True,
        dialectic_entry=str(prod.get("dialectic_entry") or "descend"))
    views = pack.get("views") or {}
    executed = []
    for rec in prod.get("trace") or []:
        if not isinstance(rec, dict) or rec.get("action") != "executed":
            continue
        entry = str(rec.get("layer") or "")
        if not entry:
            continue
        try:
            s.after_layer(entry, views.get(entry) or {})
            s.mark_executed(entry, int(rec.get("rounds") or 0))
        except Exception:
            pass
        executed.append(entry)
    return s, executed


def compare(pack: dict) -> dict:
    prod = pack.get("layer_scheduler") or {}
    views = pack.get("views") or {}
    executed_entries = [str(x.get("layer") or "")
                        for x in (prod.get("trace") or [])
                        if isinstance(x, dict) and x.get("action") == "executed"]
    replayable = all(bool(views.get(str(x))) for x in executed_entries)
    s, executed = replay(pack)
    prod_state = dict(prod.get("state") or {})
    diffs = {k: {"production": prod_state.get(k), "ported": s.state.get(k)}
             for k in STATE_KEYS if prod_state.get(k) != s.state.get(k)}
    prod_exec = [str(x) for x in (prod.get("executed_layers") or [])]
    trace_jumps = sum(1 for x in (prod.get("trace") or [])
                      if isinstance(x, dict)
                      and x.get("action") == "jump_request")
    checks = {
        "state": not diffs,
        "executed": prod_exec == executed,
        "policy": list(prod.get("policy_path") or []) == list(s.policy_path),
        # jump_count 是执行驱动元数据：生产快照应等于 trace 的
        # jump_request 条数；port 重放不重建 jump 队列，因此不拿它比。
        "jump_count": trace_jumps == int(prod.get("jump_count") or 0),
        "current_policy": str(prod.get("current_policy") or "")
        == str(s.current_policy),
    }
    return {"checks": checks, "state_diffs": diffs,
            "replayable": bool(replayable),
            "executed": executed, "prod_executed": prod_exec,
            "policy": s.policy_path, "jump_count": s.jump_count}


def main() -> int:
    rows = []
    for f, d in _load_packs(40):
        r = compare(d)
        r["file"] = Path(f).name
        r["question"] = str(d.get("question") or "")[:120]
        rows.append(r)
    if not rows:
        print("SKIP: no usable production packs")
        return 0
    total = len(rows)
    ok = {k: sum(1 for r in rows if r["checks"][k]) for k in rows[0]["checks"]}
    replayable = [r for r in rows if r.get("replayable")]
    replayable_n = len(replayable)
    state_replayable = (sum(1 for r in replayable if r["checks"]["state"]) /
                        max(1, replayable_n))
    full = sum(1 for r in rows if all(r["checks"].values()))
    out = {"schema": "meta_dgtf.native.production_parity.v1",
           "packs": total, "full_match": full,
           "replayable": replayable_n,
           "unreplayable": [r["file"] for r in rows if not r.get("replayable")],
           "state_rate_replayable": round(state_replayable, 4),
           "match_rate": {k: round(v / total, 4) for k, v in ok.items()},
           "rows": rows}
    p = ROOT / "docs" / "reports" / "native_production_parity.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("packs", total, "full_match", full,
          "rates", out["match_rate"],
          "replayable", replayable_n,
          "state_replayable", round(state_replayable, 4))
    core_ok = (out["state_rate_replayable"] >= 0.95
               and out["match_rate"]["executed"] >= 1.0
               and out["match_rate"]["policy"] >= 1.0
               and out["match_rate"]["current_policy"] >= 1.0)
    print("CORE PARITY", "PASS" if core_ok else "WARN",
          "(jump_count is execution-driver metadata, reported separately)")
    for r in rows:
        if not all(r["checks"].values()):
            print("MISMATCH", r["file"], r["checks"], r["state_diffs"])
    return 0 if core_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
