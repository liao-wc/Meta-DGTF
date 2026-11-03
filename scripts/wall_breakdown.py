# -*- coding: utf-8 -*-
"""深链路墙钟分阶段拆解（零云，只读 packed 产物）。
"""
from __future__ import annotations
import argparse, glob, json, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def _packs(patterns):
    seen = {}
    for pat in patterns:
        for f in glob.glob(str(ROOT / pat)):
            seen[str(Path(f).resolve())] = Path(f)
    return sorted(seen.values(), key=lambda p: p.stat().st_mtime, reverse=True)

def analyze(pk):
    d = json.loads(pk.read_text(encoding="utf-8", errors="replace"))
    stages = [s for s in (d.get("llm_by_stage") or []) if isinstance(s, dict)]
    rows = []
    for s in stages:
        rows.append({
            "stage": str(s.get("stage") or ""),
            "ms": round(float(s.get("ms") or 0), 1),
            "sec": round(float(s.get("ms") or 0) / 1000.0, 1),
            "calls": int(s.get("calls") or 0),
            "tokens": int(s.get("tokens") or 0),
            "ms_per_call": round(float(s.get("ms") or 0) / max(1, int(s.get("calls") or 0)), 1),
        })
    total_ms = sum(r["ms"] for r in rows)
    for r in rows:
        r["pct"] = round(100.0 * r["ms"] / total_ms, 1) if total_ms else 0.0
    rows.sort(key=lambda r: r["ms"], reverse=True)
    meta = d.get("meta") or {}
    wall = d.get("wall_sec") or meta.get("wall_sec")
    return {
        "pack": pk.name,
        "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(pk.stat().st_mtime)),
        "question": str(d.get("question") or "")[:120],
        "wall_sec": wall,
        "stage_ms_sum_sec": round(total_ms / 1000.0, 1),
        "overhead_sec": (round(float(wall) - total_ms / 1000.0, 1)
                         if wall not in (None, "") else None),
        "llm_calls": d.get("llm_calls"),
        "llm_tokens": d.get("llm_tokens"),
        "stages": rows,
    }

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--latest", type=int, default=8)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    packs = [Path(p) for p in args.paths if Path(p).is_file()]
    if not packs:
        packs = _packs(["outputs/*.packed.json",
                        "outputs/_lead_tmp_sc/*.packed.json",
                        "_audit_tmp/capability_packs_realapp/*.packed.json"])[:args.latest]
    report = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
              "packs": [analyze(p) for p in packs if p.is_file() and p.suffix == ".json"]}
    print("%-46s %8s %8s %7s %7s" % ("pack", "stages", "wall", "calls", "tokens"))
    for r in report["packs"]:
        print("%-46s %7.1fs %8s %7s %7s" % (
            r["pack"][:46], r["stage_ms_sum_sec"],
            (("%.1fs" % float(r["wall_sec"])) if r["wall_sec"] not in (None, "") else "—"),
            r["llm_calls"], r["llm_tokens"]))
        for s in r["stages"][:4]:
            print("    %-28s %7.1fs %5.1f%% calls=%d tokens=%d" % (
                s["stage"], s["sec"], s["pct"], s["calls"], s["tokens"]))
    if args.out:
        out = ROOT / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print("out ->", out)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
