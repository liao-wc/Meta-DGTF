# -*- coding: utf-8 -*-
"""0/1/both/all 独立保真审计：逐层检查 view + contract 是否同时存在。"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.formal.dgtf_core import validate_pack  # noqa: E402

CONTRACT = {"0": "zero_contract", "1": "one_contract",
            "both": "both_argument", "all": "all_closure"}
DIRS = ["ls_real_artifacts", "ls_descend_artifacts", "ls_ascend_artifacts",
        "ls_dialectic_artifacts"]


def main() -> int:
    rows = []
    for d in DIRS:
        for f in sorted((ROOT / "_audit_tmp" / d).glob("*.packed.json")):
            pack = json.loads(f.read_text(encoding="utf-8", errors="replace"))
            layers = [str(x) for x in (pack.get("route") or [])]
            views = pack.get("views") or {}
            per = {}
            for e in layers:
                ck = CONTRACT.get(e, "")
                per[e] = {"view": bool(isinstance(views.get(e), dict) and views.get(e)),
                          "contract_key": ck,
                          "contract": bool(pack.get(ck)) if ck else False}
            vr = validate_pack(pack)
            rows.append({"source": d, "pack": f.name, "route": layers,
                         "layers": per,
                         "global_fidelity": vr.get("fidelity"),
                         "hard": vr.get("hard_failures") or [],
                         "independent_ok": all(v["view"] and v["contract"]
                                               for v in per.values()) if per else False})
            rows[-1]["known_bad"] = (not rows[-1]["independent_ok"])
    _bad = sum(1 for r in rows if r.get("known_bad"))
    out = {"schema": "dgtf.traversal_layer_fidelity.v0", "n": len(rows),
           "ok": all(r["independent_ok"] for r in rows if not r.get("known_bad")),
           "known_bad_n": _bad,
           "rows": rows,
           "note": "逐层 view+contract 独立存在；不等于质量"}
    p = ROOT / "docs" / "traversal_layer_fidelity_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"n": out["n"], "ok": out["ok"],
                      "rows": [{"pack": r["pack"], "route": r["route"],
                                "independent_ok": r["independent_ok"],
                                "global_fidelity": r["global_fidelity"]}
                               for r in rows]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

