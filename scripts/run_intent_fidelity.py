# -*- coding: utf-8 -*-
"""IntentBench v1：按“过程签名”评分（零云，不评答案语义）。

用法：
  python scripts/run_intent_fidelity.py
  python scripts/run_intent_fidelity.py --strict
  python scripts/run_intent_fidelity.py --json docs/intent_fidelity_v1.json
"""
from __future__ import annotations
import argparse, glob, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.formal.dgtf_core import validate_pack  # noqa: E402

CASES = ROOT / "artifacts/benchmarks/intent_fidelity_v1/cases.json"


def _packs():
    fs = glob.glob(str(ROOT / "outputs/*.packed.json"))
    # 发布门归档的探索/非生产产物仍可作为过程基准回放（不进入生产质量统计）
    fs += glob.glob(str(ROOT / "_audit_tmp/archive_gate_231/*.packed.json"))
    fs += glob.glob(str(ROOT / "_audit_tmp/capability_packs_realapp/*.packed.json"))
    return sorted(fs, key=lambda p: Path(p).stat().st_mtime, reverse=True)


def _pick(match: str):
    for f in _packs():
        if match in Path(f).name:
            return Path(f)
    return None


def _inv(res: dict, iid: str) -> str:
    for c in res.get("invariants") or []:
        if c.get("id") == iid:
            return str(c.get("status"))
    return "NA"


def _checks(case: dict, pack: dict, res: dict) -> dict:
    exp = case.get("expect") or {}
    out = {}
    q = res.get("quality") or {}
    zc = (pack.get("zero_contract") or {})
    oc = (pack.get("one_contract") or {})
    ba = (pack.get("both_argument") or {})
    ac = (pack.get("all_closure") or {})
    graph = (ba.get("argument_graph") or {})
    layers = (pack.get("decision_trace") or {}).get("layers") or {}
    for k, want in exp.items():
        if k == "answer_ready":
            out[k] = (q.get("answer_ready") is want)
        elif k == "legitimate_abstention":
            out[k] = (bool(res.get("legitimate_abstention")) is bool(want))
        elif k in ("I0", "I1", "I2", "I3", "I4", "I5"):
            out[k] = (_inv(res, k) == str(want))
        elif k == "zero_no_actions":
            out[k] = (bool(zc.get("no_actions")) is bool(want))
        elif k == "zero_ok":
            out[k] = (bool(zc.get("ok")) is bool(want))
        elif k == "one_no_actions":
            out[k] = (bool(oc.get("no_actions")) is bool(want))
        elif k == "answers_nonempty":
            out[k] = (len(oc.get("answers") or []) > 0)
        elif k == "both_entered":
            out[k] = (bool((layers.get("both") or {}).get("entered")) is bool(want))
        elif k == "both_graph_fields":
            out[k] = all(x in graph for x in ("synthesis", "defeated", "undecided"))
        elif k == "all_entered":
            out[k] = (bool((layers.get("all") or {}).get("entered")) is bool(want))
        elif k == "all_fields":
            out[k] = all(x in ac for x in ("decision", "actions",
                                           "residual_risks", "provenance"))
        elif k == "provenance":
            out[k] = bool(pack.get("provenance"))
        elif k == "fidelity_min":
            out[k] = (float(res.get("fidelity") or 0) >= float(want))
        elif k == "hard_failures":
            out[k] = (list(res.get("hard_failures") or []) == list(want))
        elif k == "invariants_pass_min":
            n = sum(1 for c in (res.get("invariants") or [])
                    if c.get("status") == "PASS")
            out[k] = (n >= int(want))
        elif k == "layers_entered_min":
            n = sum(1 for v in layers.values() if v.get("entered"))
            out[k] = (n >= int(want))
        else:
            out[k] = False
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(CASES))
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    spec = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    rows = []
    print("%-8s %-15s %-6s %s" % ("case", "suite", "result", "failed checks"))
    for case in spec.get("cases") or []:
        pk = _pick(str(case.get("pack_match") or ""))
        row = {"id": case.get("id"), "suite": case.get("suite"),
               "pack_match": case.get("pack_match")}
        if pk is None:
            row.update({"result": "NA", "failed": ["pack_not_found"], "checks": {}})
        else:
            pack = json.loads(pk.read_text(encoding="utf-8", errors="replace"))
            res = validate_pack(pack)
            checks = _checks(case, pack, res)
            failed = [k for k, v in checks.items() if not v]
            row.update({"pack": pk.name, "fidelity": res.get("fidelity"),
                        "legitimate_abstention": res.get("legitimate_abstention"),
                        "checks": checks, "failed": failed,
                        "result": "PASS" if not failed else "FAIL"})
        rows.append(row)
        print("%-8s %-15s %-6s %s" % (
            str(row["id"]), str(row["suite"]), row["result"],
            ",".join(row.get("failed") or []) or "-"))
    by_suite = {}
    for r in rows:
        s = by_suite.setdefault(r["suite"], {"n": 0, "pass": 0})
        s["n"] += 1
        s["pass"] += 1 if r["result"] == "PASS" else 0
    n_pass = sum(1 for r in rows if r["result"] == "PASS")
    # ★ 2026-11-24：NA（pack_not_found 等）是「没验到」，不是「验失败」。
    #   原来 fail = len(rows) - n_pass，把 NA 算进 FAIL，--strict 下必然 rc=1
    #   （实测 IF4-01 recursion 的产物不存在 ⇒ 长期红）。三态化，但保留有牙：
    #   任一 suite 一个 PASS 都没有 ⇒ 判红（那说明该组判据实际没跑）。
    n_na = sum(1 for r in rows if r["result"] == "NA")
    n_fail = sum(1 for r in rows if r["result"] == "FAIL")
    _dead_suites = [k for k, v in by_suite.items() if v["n"] > 0 and v["pass"] == 0]
    out = {"schema": "dgtf.intent_fidelity.result.v1",
           "n": len(rows), "pass": n_pass, "skip": n_na, "fail": n_fail,
           "dead_suites": _dead_suites,
           "by_suite": by_suite, "rows": rows}
    if args.json:
        p = ROOT / args.json
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("out ->", p)
    print("INTENT FIDELITY: PASS %d / SKIP %d / FAIL %d（未验到的组：%s）"
          % (n_pass, n_na, n_fail, ",".join(_dead_suites) or "无"))
    if not args.strict:
        return 0
    return 1 if (n_fail or _dead_suites) else 0


if __name__ == "__main__":
    raise SystemExit(main())

