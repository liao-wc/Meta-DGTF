# -*- coding: utf-8 -*-
"""零成本 enforce-loss 审计：用 shadow 真跑产物模拟“若强制跳过”会丢什么。

不是质量 A/B：只对比实际 4 层产物 vs 裁剪到 0/1 后的结构损失。
"""
from __future__ import annotations

import copy
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.formal.dgtf_core import validate_pack  # noqa: E402


def main() -> int:
    fs = sorted((ROOT / "_audit_tmp" / "ls_real_artifacts").glob("*.packed.json"),
                key=lambda p: p.stat().st_mtime, reverse=True)
    if not fs:
        print("no shadow pack"); return 1
    actual = json.loads(fs[0].read_text(encoding="utf-8", errors="replace"))
    skipped = [t["layer"] for t in (actual.get("layer_scheduler") or {}).get("trace") or []
               if t.get("action") == "skip"]
    constructed = False
    if not skipped:
        # V2.4.1 自然产物不再含 skip trace；用调度器构造计划跳层（见 _scheduler_scenario.py）
        try:
            sys.path.insert(0, str(ROOT / "scripts"))
            from _scheduler_scenario import constructed_guard_run
            _c = constructed_guard_run(actual)
            skipped = list(_c["planned_skips"])
            constructed = True
        except Exception:  # noqa: BLE001
            constructed = False
    sim = copy.deepcopy(actual)
    keep = [e for e in (actual.get("route") or []) if e not in skipped]
    sim["route"] = keep
    sim.setdefault("dispatch", {})["order"] = keep
    sim["dispatch"]["ran"] = keep
    for e in skipped:
        sim.get("views", {}).pop(e, None)
    for k in ("both_argument", "all_closure"):
        sim.pop(k, None)
    sim["quality"] = dict(sim.get("quality") or {})
    sim["quality"]["answer_ready"] = False
    sim["quality"]["answer_quality"] = "not_measured_enforce_sim"
    sim["quality"]["answer_ready_reason"] = "enforce 模拟：未真实跑裁剪层"
    vr_a = validate_pack(actual)
    vr_s = validate_pack(sim)
    allc = actual.get("all_closure") or {}
    both = (actual.get("views") or {}).get("both") or {}
    out = {
        "schema": "dgtf.layer_scheduler_enforce_loss.v0",
        "pack": fs[0].name,
        "actual_route": actual.get("route"),
        "planned_skips": skipped,
        "constructed": constructed,
        "sim_route": keep,
        "actual": {"layers": len(actual.get("route") or []),
                   "fidelity": vr_a.get("fidelity"),
                   "hard": vr_a.get("hard_failures")},
        "sim": {"layers": len(keep), "fidelity": vr_s.get("fidelity"),
                "hard": vr_s.get("hard_failures")},
        "lost": {
            "both_threads": len(both.get("threads") or []),
            "both_duels": len(both.get("duel_suspensions") or []),
            "all_actions": len(allc.get("actions") or []),
            "all_not_do": len(allc.get("not_do") or []),
            "all_residual": len(allc.get("residual_risks") or []),
            "all_decision": bool(str(allc.get("decision") or "").strip()),
        },
        "note": "零成本结构损失；sim quality 不可测；不能据此判定 enforce 安全/不安全",
    }
    p = ROOT / "docs" / "layer_scheduler_enforce_loss_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

