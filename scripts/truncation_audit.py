# -*- coding: utf-8 -*-
"""截断审计：找出「过程 verified 但 answer_ready=false 且停因为体力耗尽/预算」的产物。"""
from __future__ import annotations
import argparse, glob, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/"dgtf_engine"))
from dgtf_v2.formal.dgtf_core import validate_pack

def main() -> int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/truncation_audit_latest.json")
    args=ap.parse_args()
    files=[]
    for pat in ("outputs/*.packed.json","outputs/_lead_tmp_sc/*.packed.json",
                "_audit_tmp/archive_gate_*/*.packed.json",
                "_audit_tmp/blind_cloud_artifacts/*.packed.json"):
        files += glob.glob(str(ROOT/pat))
    rows=[]
    for f in files:
        try:
            d=json.loads(Path(f).read_text(encoding="utf-8",errors="replace"))
        except Exception:
            continue
        q=d.get("quality") or {}
        if str(q.get("answer_quality"))!="verified" or q.get("answer_ready") is not False:
            continue
        reasons=[]
        for v in (d.get("views") or {}).values():
            if isinstance(v,dict):
                sr=str(v.get("stop_reason") or "")
                if any(k in sr for k in ("体力耗尽","预算用尽","截断")):
                    reasons.append(sr[:160])
        if reasons:
            try:
                vr=validate_pack(d)
                i6={c["id"]:c["status"] for c in (vr.get("invariants") or [])}.get("I6")
            except Exception:
                i6="NA"
            rows.append({"pack":Path(f).name,"qtype":(d.get("decision_trace") or {}).get("question_type"),
                         "ready_reason":str(q.get("answer_ready_reason") or "")[:120],
                         "i6":i6,"stops":reasons[:2]})
    i6_fail=[r for r in rows if r.get("i6")!="PASS"]
    out={"schema":"dgtf.truncation_audit.v1","n":len(rows),
         "i6_fail_n":len(i6_fail),"i6_fail":[r["pack"] for r in i6_fail],"rows":rows}
    p=ROOT/args.json; p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding="utf-8")
    print(json.dumps({"n":len(rows),"i6_fail_n":len(i6_fail),
                      "i6_fail":out["i6_fail"],"examples":rows[:5]},ensure_ascii=False,indent=1)[:3000])
    print("out ->",p)
    return 0

if __name__=="__main__":
    raise SystemExit(main())

