# -*- coding: utf-8 -*-
"""初衷保真状态汇总（零云，不依赖 App 发布）。

读取：
  docs/intent_fidelity_v1.json   IntentBench 结果
  docs/dgtf_fidelity_30.json     DGTF-Core trace 批量结果
  docs/claims_ledger.md          主张状态
输出 JSON；可选写 docs/fidelity_status_latest.json。
"""
from __future__ import annotations
import argparse, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def collect() -> dict:
    out = {"schema": "dgtf.fidelity_status.v1", "intent": None,
           "trace": None, "blind": None, "gate": None,
           "claims_audit": None, "review": None,
           "truncation": None, "quarantine": None, "claims": {}}
    pi = ROOT / "docs" / "intent_fidelity_v1.json"
    if pi.is_file():
        d = json.loads(pi.read_text(encoding="utf-8", errors="replace"))
        out["intent"] = {"n": d.get("n"), "pass": d.get("pass"),
                         "fail": d.get("fail"),
                         "by_suite": d.get("by_suite") or {}}
    pt = ROOT / "docs" / "dgtf_fidelity_30.json"
    if pt.is_file():
        d = json.loads(pt.read_text(encoding="utf-8", errors="replace"))
        vals = [float(x) for x in (d.get("packed_fidelity") or []) if x is not None]
        out["trace"] = {"n": d.get("n"),
                        "hard_failures": d.get("hard_failures"),
                        "legitimate_abstentions": d.get("legitimate_abstentions"),
                        "fidelity_mean": round(sum(vals) / len(vals), 4) if vals else None,
                        "fidelity_min": round(min(vals), 4) if vals else None}
    pb = ROOT / "docs" / "blind_v1_results.json"
    if pb.is_file():
        d = json.loads(pb.read_text(encoding="utf-8", errors="replace"))
        out["blind"] = {"n": d.get("n"), "pass": d.get("pass"), "fail": d.get("fail")}
    pg = ROOT / "docs" / "fidelity_gate_latest.json"
    if pg.is_file():
        d = json.loads(pg.read_text(encoding="utf-8", errors="replace"))
        out["gate"] = {"ts": d.get("ts"), "ok": d.get("ok"),
                       "pass": d.get("pass"), "fail": d.get("fail"),
                       "checks": [c.get("name") for c in (d.get("checks") or [])]}
    pa = ROOT / "docs" / "claims_audit_latest.json"
    if pa.is_file():
        d = json.loads(pa.read_text(encoding="utf-8", errors="replace"))
        out["claims_audit"] = {"n": d.get("n"), "ok": d.get("ok"),
                               "counts": d.get("counts") or {}}
    pr = ROOT / "docs" / "blind_review_v1" / "scores_summary.json"
    if pr.is_file():
        d = json.loads(pr.read_text(encoding="utf-8", errors="replace"))
        out["review"] = {"status": "scored", "n": d.get("n"),
                         "mean": d.get("mean")}
    else:
        out["review"] = {"status": "pending", "reason": "no external scores"}
    pt = ROOT / "docs" / "truncation_audit_latest.json"
    if pt.is_file():
        d = json.loads(pt.read_text(encoding="utf-8", errors="replace"))
        out["truncation"] = {"n": d.get("n"), "i6_fail_n": d.get("i6_fail_n")}
    pq = ROOT / "docs" / "i6_quarantine_latest.json"
    if pq.is_file():
        d = json.loads(pq.read_text(encoding="utf-8", errors="replace"))
        out["quarantine"] = {"n": d.get("n")}
    pc = ROOT / "docs" / "claims_ledger.md"
    if pc.is_file():
        counts = {}
        for line in pc.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(parts) >= 5 and parts[0].startswith("C"):
                st = parts[-1].split()[0].strip("*").strip()
                if st:
                    counts[st] = counts.get(st, 0) + 1
        out["claims"] = counts
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    d = collect()
    print(json.dumps(d, ensure_ascii=False, indent=1))
    if args.out:
        p = ROOT / args.out
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print("out ->", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

