# -*- coding: utf-8 -*-
"""停止判据审计：结构饱和度「已触发但被推迟」的样本。"""
from __future__ import annotations
import argparse, glob, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent


def main() -> int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--json", default="docs/stop_criteria_audit_latest.json")
    a=ap.parse_args()
    files=[]
    for pat in ("outputs/*.packed.json","_audit_tmp/archive_gate_*/*.packed.json",
                "_audit_tmp/blind_cloud_artifacts/*.packed.json"):
        files += glob.glob(str(ROOT/pat))
    rows=[]
    for f in files:
        try: d=json.loads(Path(f).read_text(encoding="utf-8",errors="replace"))
        except Exception: continue
        for layer,v in (d.get("views") or {}).items():
            if not isinstance(v,dict): continue
            sr=str(v.get("stop_reason") or "")
            if ("结构饱和度判定" in sr) and ("推迟" in sr):
                rows.append({"pack":Path(f).name,"layer":layer,
                             "stop":sr[:260]})
    out={"schema":"dgtf.stop_criteria_audit.v1","n":len(rows),"rows":rows}
    p=ROOT/a.json; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding="utf-8")
    print(json.dumps({"n":len(rows),"rows":rows[:5]},ensure_ascii=False,indent=1)[:4000])
    print("out ->",p)
    return 0

if __name__=="__main__":
    raise SystemExit(main())

