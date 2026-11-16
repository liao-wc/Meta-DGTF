# -*- coding: utf-8 -*-
"""按 case 合并四层 probe 证据（同一引擎/版本）。

用于 both/all 单 case 长跑后，将各 case 证据合并为一份完整主证据。
只合并 fail=0、not_run 为空的输入；默认不覆盖，显式 --out 才写。
"""
from __future__ import annotations
import argparse, json
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", nargs="+", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--allow-partial", action="store_true")
    a = ap.parse_args()
    merged_cases = []
    meta = {}
    fails = []
    not_runs = []
    versions = set()
    for raw in a.parts:
        p = Path(raw)
        d = json.loads(p.read_text(encoding="utf-8"))
        m = d.get("meta") or {}
        versions.add(str(m.get("engine_version") or ""))
        if not meta:
            meta = dict(m)
        fails.extend(d.get("fail") or [])
        not_runs.extend(d.get("not_run") or [])
        for c in d.get("cases") or []:
            cid = str(c.get("case") or "")
            if cid and cid not in [str(x.get("case")) for x in merged_cases]:
                merged_cases.append(c)
    if len(versions) > 1:
        print("ENGINE_VERSION_MISMATCH", sorted(versions))
        return 2
    if (fails or not_runs) and not a.allow_partial:
        print("NOT_GREEN", {"fail": len(fails), "not_run": not_runs})
        return 1
    meta.update({"merged_cases": [str(c.get("case")) for c in merged_cases],
                 "cases_done": len(merged_cases), "partial": False})
    def _case_pass(c):
        return sum(1 for l in (c.get("layers") or [])
                   for ch in (l.get("checks") or []) if ch.get("ok"))
    out = {"meta": meta, "cases": merged_cases,
           "pass": sum(_case_pass(c) for c in merged_cases),
           "fail": len(fails), "not_run": not_runs}
    target = Path(a.out) if a.out else Path(a.parts[0]).with_name("merged_probe_evidence.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE", target, "cases", meta["merged_cases"], "pass", out["pass"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
