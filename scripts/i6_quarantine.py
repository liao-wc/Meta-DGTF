# -*- coding: utf-8 -*-
"""I6 历史缺口隔离：只标注/隔离，不改写历史产物。"""
from __future__ import annotations
import argparse, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
AUDIT=ROOT/"docs"/"truncation_audit_latest.json"
MAN=ROOT/"docs"/"i6_quarantine_latest.json"


def main() -> int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--write",action="store_true")
    ap.add_argument("--check",action="store_true")
    a=ap.parse_args()
    if a.write:
        d=json.loads(AUDIT.read_text(encoding="utf-8"))
        packs=[]
        for r in d.get("rows") or []:
            if r.get("i6")!="PASS":
                packs.append({"pack":r.get("pack"),"qtype":r.get("qtype"),
                              "ready_reason":r.get("ready_reason") or "",
                              "i6":r.get("i6")})
        out={"schema":"dgtf.i6_quarantine.v1","n":len(packs),
             "policy":"历史产物不改写；仅从当前 readiness 声明/最近窗口隔离；若进入最近 30 份则判红。",
             "packs":packs}
        MAN.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding="utf-8")
        print(json.dumps({"n":len(packs)},ensure_ascii=False)); print("out ->",MAN)
        return 0
    if not MAN.is_file():
        print("FAIL i6_quarantine: manifest missing"); return 1
    m=json.loads(MAN.read_text(encoding="utf-8"))
    names={p.get("pack") for p in (m.get("packs") or [])}
    fs=sorted((ROOT/"outputs").glob("*.packed.json"),
              key=lambda p:p.stat().st_mtime, reverse=True)[:30]
    cur=[p.name for p in fs if p.name in names]
    print(json.dumps({"n":len(names),"in_latest30":cur,
                      "ok":not cur},ensure_ascii=False,indent=1))
    return 0 if not cur else 1


if __name__=="__main__":
    raise SystemExit(main())

