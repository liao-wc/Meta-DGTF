# -*- coding: utf-8 -*-
"""范围感知 v2：jieba 词级重叠复核 36 份样本。"""
from __future__ import annotations
import json, re
from pathlib import Path
import jieba
ROOT=Path(__file__).resolve().parent.parent
AUD=ROOT/"docs"/"stop_criteria_audit_latest.json"
STOP=set("的 是 在 与 和 了 吗 请 给出 最终 以及 并 列出 如何 什么 哪些 一个 这个 那个 我们 你 我 要 会 能 可以 不 没有 还是 优先 是否 应 该 为 对 把 被 让 从 到 中 上 下 里 外 这 那 有 无 与 及 等 以 于 就 都 也 很 更 最 再 又 只 但 而 或 如果 因为 所以 通过 进行 需要 应该".split())

def toks(s):
    return [w.strip() for w in jieba.cut(str(s or "")) if len(w.strip())>=2 and w.strip() not in STOP]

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
        q=str(d.get("question") or ""); qt=set(toks(q))
        untouched=[u for u in (v.get("untouched") or []) if isinstance(u,dict) and str(u.get("desc") or "").strip()]
        flags=[]
        for u in untouched:
            desc=str(u.get("desc") or ""); dt=set(toks(desc))
            hit=qt & dt
            ratio=len(hit)/max(1,len(qt))
            ins=ratio>=0.25 or any(len(t)>=2 and t in desc for t in qt)
            flags.append({"desc":desc[:100],"in_scope":ins,"overlap":round(ratio,3),"hit":sorted(hit)[:6]})
        in_n=sum(1 for x in flags if x["in_scope"])
        out.append({"pack":name,"layer":layer,"q":q[:80],"untouched_n":len(flags),
                    "in_scope_n":in_n,"out_scope_n":len(flags)-in_n,
                    "could_stop_safely": in_n==0 and len(flags)>0,"items":flags[:6]})
    safe=[x for x in out if x["could_stop_safely"]]
    res={"schema":"dgtf.stop_scope_analysis.v2","n":len(out),"safe_natural_stop_n":len(safe),
         "rows":out}
    p=ROOT/"docs"/"stop_scope_analysis_v2_latest.json"
    p.write_text(json.dumps(res,ensure_ascii=False,indent=1),encoding="utf-8")
    print(json.dumps({"n":len(out),"safe_natural_stop_n":len(safe),
                      "safe_layers":[(x["pack"][:32],x["layer"],x["in_scope_n"]) for x in safe[:10]]},
                     ensure_ascii=False,indent=1)[:3000])
    print("out ->",p)
    return 0

if __name__=="__main__":
    raise SystemExit(main())

