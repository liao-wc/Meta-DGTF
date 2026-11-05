# -*- coding: utf-8 -*-
"""DGTF Trace Check：对 packed 产物做“过程保真”检查（零云）。

用法：
  python scripts/dgtf_trace_check.py --latest 10
  python scripts/dgtf_trace_check.py outputs/xxx.packed.json --json out.json
  python scripts/dgtf_trace_check.py --latest 10 --strict
"""
from __future__ import annotations
import argparse, glob, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2.formal.dgtf_core import validate_pack  # noqa: E402


def _packs(args):
    if args.paths:
        return [Path(p) for p in args.paths if Path(p).is_file()]
    fs = []
    for pat in ("outputs/*.packed.json", "outputs/_lead_tmp_sc/*.packed.json",
                "_audit_tmp/capability_packs_realapp/*.packed.json"):
        fs += glob.glob(str(ROOT / pat))
    fs = sorted(set(fs), key=lambda p: Path(p).stat().st_mtime, reverse=True)
    if getattr(args, "completed_only", False):
        keep = []
        for f in fs:
            try:
                d = json.loads(Path(f).read_text(encoding="utf-8", errors="replace"))
                if ((d.get("layer_scheduler") or {}).get("goal") or {}).get("reached_end") is not True:
                    continue
                views = d.get("views") or {}
                if any("dry-layer" in str((v or {}).get("stop_reason") or "")
                       for v in views.values() if isinstance(v, dict)):
                    continue
                keep.append(f)
            except Exception:  # noqa: BLE001
                pass
        fs = keep or fs
    return [Path(p) for p in fs[:args.latest]]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--latest", type=int, default=10)
    ap.add_argument("--json", default="")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--completed-only", action="store_true")
    args = ap.parse_args()
    rows = []
    print("%-46s %8s %-12s %s" % ("pack", "fidelity", "hard_failures", "legit_abstain"))
    for pk in _packs(args):
        try:
            pack = json.loads(pk.read_text(encoding="utf-8", errors="replace"))
            res = validate_pack(pack)
        except Exception as e:  # noqa: BLE001
            res = {"schema": "dgtf.fidelity.v1", "error": "%s: %s" % (type(e).__name__, e),
                   "hard_failures": ["ERROR"], "quality": {}}
        res["pack"] = pk.name
        rows.append(res)
        print("%-46s %8s %-12s %s" % (
            pk.name[:46],
            (("%.4f" % res["fidelity"]) if res.get("fidelity") is not None else "—"),
            ",".join(res.get("hard_failures") or []) or "—",
            "yes" if res.get("legitimate_abstention") else "no"))
        for c in res.get("invariants") or []:
            if c.get("status") == "FAIL":
                print("    FAIL %s %s :: %s" % (c["id"], c["name"], c["detail"]))
    out = {"schema": "dgtf.fidelity.batch.v1", "n": len(rows),
           "packed_fidelity": [r.get("fidelity") for r in rows if r.get("fidelity") is not None],
           "hard_failures": sum(1 for r in rows if r.get("hard_failures")),
           "legitimate_abstentions": sum(1 for r in rows if r.get("legitimate_abstention")),
           "rows": rows}
    if args.json:
        p = ROOT / args.json
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print("out ->", p)
    bad = out["hard_failures"]
    print("SUMMARY: n=%d hard_failures=%d legit_abstain=%d" % (
        len(rows), bad, out["legitimate_abstentions"]))
    return 1 if (args.strict and bad) else 0


if __name__ == "__main__":
    raise SystemExit(main())

