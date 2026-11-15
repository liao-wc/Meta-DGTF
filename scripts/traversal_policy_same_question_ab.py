# -*- coding: utf-8 -*-
"""同题三 policy A/B：同一问题下的真实本地跑对比（质量仍可能不可判定）。"""
from __future__ import annotations

import glob
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.ontology import build_report  # noqa: E402

Q = "如何理解创造与秩序的关系？"


def _load(p):
    return json.loads(Path(p).read_text(encoding="utf-8", errors="replace"))


def main() -> int:
    arch = ROOT / "_audit_tmp" / "ls_ab_same_artifacts"
    packs = sorted(arch.glob("*.packed.json"), key=lambda p: p.stat().st_mtime)[-2:]
    arch.mkdir(parents=True, exist_ok=True)
    rows = []
    for p in packs:
        d = _load(p)
        if str(d.get("question")) != Q:
            continue
        ls = d.get("layer_scheduler") or {}
        rep = build_report(d)
        q = d.get("quality") or {}
        rows.append({"policy": ls.get("entry_policy"), "pack": p.name,
                     "tokens": d.get("llm_tokens"), "calls": d.get("llm_calls"),
                     "views": list((d.get("views") or {}).keys()),
                     "goal": ls.get("goal"),
                     "answer_ready": q.get("answer_ready"),
                     "answer_quality": q.get("answer_quality"),
                     "integration": (rep.get("integration") or {}).get("mode"),
                     "generativity": (rep.get("generativity") or {}).get("events_total"),
                     "falsifiability": (rep.get("falsifiability") or {}).get("has_reversal_conditions")})
        # 已在归档目录；无需再复制
    # dialectic 同题真实跑在归档里
    # ★ 同题对比必须取"同题"的 dialectic 包，而不是目录里最新那份（目录新旧会被其他判据牵动）
    _dias = [p for p in (ROOT / "_audit_tmp" / "ls_dialectic_artifacts").glob("*.packed.json")
             if str(_load(p).get("question")) == Q]
    df = max(_dias, key=lambda p: p.stat().st_mtime) if _dias else None
    if df is None:
        out = {"schema": "dgtf.traversal_policy_same_question_ab.v0", "question": Q,
               "n": len(rows), "rows": rows, "quality_comparable": False,
               "note": "缺同题 dialectic 归档包"}
        (ROOT / "docs" / "traversal_policy_same_question_ab_latest.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=1)[:2000])
        return 1
    dd = _load(df)
    if True:
        ls = dd.get("layer_scheduler") or {}
        rep = build_report(dd)
        q = dd.get("quality") or {}
        rows.append({"policy": "dialectic", "pack": df.name,
                     "tokens": dd.get("llm_tokens"), "calls": dd.get("llm_calls"),
                     "views": list((dd.get("views") or {}).keys()),
                     "goal": ls.get("goal"),
                     "answer_ready": q.get("answer_ready"),
                     "answer_quality": q.get("answer_quality"),
                     "integration": (rep.get("integration") or {}).get("mode"),
                     "generativity": (rep.get("generativity") or {}).get("events_total"),
                     "falsifiability": (rep.get("falsifiability") or {}).get("has_reversal_conditions")})
    out = {"schema": "dgtf.traversal_policy_same_question_ab.v0",
           "question": Q, "n": len(rows), "rows": rows,
           "quality_comparable": all(r.get("answer_ready") is False for r in rows) is False,
           "note": "同题真实跑；若全 unverified，则质量不可比较，只能比过程/成本"}
    p = ROOT / "docs" / "traversal_policy_same_question_ab_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:5000])
    return 0 if len(rows) == 3 else 1


if __name__ == "__main__":
    raise SystemExit(main())

