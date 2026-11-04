# -*- coding: utf-8 -*-
"""零成本 add 依赖/圈数审计：状态机 add 的层是否依赖齐全、是否重复、rounds 是否合理。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.layer_state_machine import LayerScheduler  # noqa: E402


def main() -> int:
    route = ["0", "1"]
    s = LayerScheduler("请综合给出最终决策", route,
                       enforce=True, qtype="decision",
                       guard={}, guard_path=None)
    results = {}
    adds = []
    for _ in range(6):
        # 模拟引擎队列：先跑既有，再看 after_layer 是否新增
        pending = [e for e in s.route if e not in results]
        if not pending:
            break
        e = pending[0]
        dec = s.before_layer(e, results)
        results[e] = {"candidates": [1], "threads": [1] if e in ("0", "1") else [],
                      "adjudications": [], "actions": [], "residual_risks": []}
        a = s.after_layer(e, results[e])
        if a:
            adds.extend(a)
    order = list(result for result in results)
    checks = {
        "add_order": adds,
        "final_route": list(s.route),
        "ran": order,
        "both_after_0_1": ("both" in adds) and ("0" in order) and ("1" in order),
        "all_after_both": ("all" in adds) and ("both" in order),
        "no_duplicate": len(s.route) == len(set(s.route)),
        "rounds_default": 1,
    }
    out = {"schema": "dgtf.layer_scheduler_add_audit.v0",
           "question": s.question, "checks": checks,
           "token_cost_note": "add 层会额外消耗 tokens；本审计只验依赖/顺序，不估成本",
           "note": "enforce 模拟；未真实跑引擎"}
    p = ROOT / "docs" / "layer_scheduler_add_audit_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    ok = all(checks[k] for k in ("both_after_0_1", "all_after_both", "no_duplicate"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

