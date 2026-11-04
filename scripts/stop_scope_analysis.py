# -*- coding: utf-8 -*-
"""范围感知分析：36 份「结构饱和被推迟」样本里，未深入方向是否真的在题面内。"""
from __future__ import annotations
import json, re
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
AUD=ROOT/"docs"/"stop_criteria_audit_latest.json"


def _grams(s: str, n: int = 2):
    s=re.sub(r"\s+","",s or "")
    return {s[i:i+n] for i in range(max(0,len(s)-n+1))} or {s}


def _in_scope(desc: str, question: str) -> tuple[bool,float]:
    a=_grams(desc); b=_grams(question)
    if not a or not b: return (False,0.0)
    ov=len(a & b)/max(1,len(a))
    # 明确题面域关键词也算在范围内
    keys=("安全","速度","成本","部署","决策","风险","未解决","整合","方案","模型","预算")
    hit=any(k in desc and k in question for k in keys)
    return (ov>=0.08 or hit, round(ov,4))


def main() -> int:
    rows=json.loads(AUD.read_text(encoding="utf-8")).get("rows") or []
    out=[]
    for r in rows:
        name=r.get("pack"); layer=r.get("layer")
        cands=list((ROOT/"outputs").glob(name))+list((ROOT/"_audit_tmp").glob("archive_gate_*/"+name))+list((ROOT/"_audit_tmp/blind_cloud_artifacts").glob(name))
        if not cands: continue
        try: d=json.loads(cands[0].read_text(encoding="utf-8",errors="replace"))
        except Exception: continue
        v=(d.get("views") or {}).get(layer) or {}
        q=str(d.get("question") or "")
        untouched=[u for u in (v.get("untouched") or []) if isinstance(u,dict) and str(u.get("desc") or "").strip()]
        flags=[]
        for u in untouched:
            ins,ov=_in_scope(str(u.get("desc") or ""),q)
            flags.append({"desc":str(u.get("desc"))[:100],"in_scope":ins,"overlap":ov})
        in_n=sum(1 for x in flags if x["in_scope"])
        out.append({"pack":name,"layer":layer,"q":q[:80],"untouched_n":len(flags),
                    "in_scope_n":in_n,"out_scope_n":len(flags)-in_n,
                    "could_stop_safely": in_n==0 and len(flags)>0,
                    "items":flags[:6]})
    safe=sum(1 for x in out if x["could_stop_safely"])
    res={"schema":"dgtf.stop_scope_analysis.v1","n":len(out),
         "safe_natural_stop_n":safe,"rows":out}
    p=ROOT/"docs"/"stop_scope_analysis_latest.json"
    p.write_text(json.dumps(res,ensure_ascii=False,indent=1),encoding="utf-8")
    print(json.dumps({"n":len(out),"safe_natural_stop_n":safe,
                      "examples":[{k:x[k] for k in ("pack","layer","untouched_n","in_scope_n","out_scope_n","could_stop_safely")} for x in out[:8]]},
                     ensure_ascii=False,indent=1)[:4000])
    print("out ->",p)
    return 0

if __name__=="__main__":
    raise SystemExit(main())

