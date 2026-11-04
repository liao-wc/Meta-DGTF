# -*- coding: utf-8 -*-
"""状态选层的离线审计：用最近产物反推状态，比较 selector 路线与真实 route。

注意：这是事后审计，不是在线 A/B；不能证明“省层不降质”。
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.state_selector import select  # noqa: E402


def infer_state(d: dict) -> dict:
    q = d.get("quality") or {}
    dt = d.get("decision_trace") or {}
    qtype = str(dt.get("question_type") or "")
    views = d.get("views") or {}
    both = views.get("both") if isinstance(views.get("both"), dict) else {}
    threads = len((both or {}).get("threads") or [])
    reason = str(q.get("answer_ready_reason") or "")
    unknown = (q.get("answer_ready") is False and any(
        k in reason for k in ("证据", "未知", "不可判定", "留白", "未覆盖")))
    return {"qtype": qtype if qtype in ("fact", "boundary", "decision", "conflict", "open") else "open",
            "unknown": unknown,
            "evidence_ready": bool(q.get("answer_ready")),
            "tension": bool(threads > 0),
            "decision_needed": qtype in ("boundary", "decision"),
            "integration_needed": qtype in ("boundary", "decision")}


def main() -> int:
    fs = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                key=lambda p: Path(p).stat().st_mtime, reverse=True)[:20]
    rows = []
    for f in fs:
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        actual = [str(x) for x in (d.get("route") or [])]
        sel = select(str(d.get("question") or ""), infer_state(d))
        skipped = [e for e in actual if e not in sel["execution_route"]]
        risk = []
        if "both" in skipped and infer_state(d)["tension"]:
            risk.append("skip_both_with_tension")
        if "all" in skipped and infer_state(d)["decision_needed"]:
            risk.append("skip_all_with_decision")
        rows.append({"pack": Path(f).name,
                     "qtype": sel["qtype"],
                     "actual": actual,
                     "selected": sel["selected_layers"],
                     "execution": sel["execution_route"],
                     "skipped": skipped,
                     "risks": risk})
    out = {"schema": "dgtf.state_route_ab.v0", "n": len(rows),
           "skipped_layers_total": sum(len(r["skipped"]) for r in rows),
           "risk_rows": sum(1 for r in rows if r["risks"]),
           "rows": rows,
           "note": "事后审计；不是在线质量 A/B；不能证明省层不降质"}
    p = ROOT / "docs" / "state_route_ab_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"n": out["n"], "skipped_layers_total": out["skipped_layers_total"],
                      "risk_rows": out["risk_rows"],
                      "examples": rows[:5]}, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

