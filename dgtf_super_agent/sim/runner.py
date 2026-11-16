"""仿真台入口。

    python -m dgtf_super_agent.sim.runner --selftest
    python -m dgtf_super_agent.sim.runner --matrix --json-out docs/sim_report_latest.json

退出码：0 全绿；1 有红；2 运行环境错误。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .scenario import (build_answer_matrix, build_routing_matrix, run_case)
from .scenarios_autonomy import build_loop_matrix, run_loop_case
from .trace import Trace


def _summary(results):
    total = len(results)
    bad = [r for r in results if not r["ok"]]
    by_tier = {}
    for r in results:
        t = by_tier.setdefault(r["tier"], {"n": 0, "fail": 0})
        t["n"] += 1
        if not r["ok"]:
            t["fail"] += 1
    return {"total": total, "passed": total - len(bad), "failed": len(bad),
            "failures": [{"cid": r["cid"], "why": (r["detail"] or {}).get("why") or r["detail"]}
                         for r in bad][:20],
            "by_tier": by_tier}


def _run(cases, label):
    t0 = time.perf_counter()
    results = []
    for c in cases:
        try:
            results.append(run_case(c))
        except Exception as exc:  # noqa: BLE001
            tr = Trace()
            tr.add("crash", err="%s: %s" % (type(exc).__name__, str(exc)[:200]))
            results.append({"cid": c.cid, "tier": c.tier, "shape": c.shape,
                            "fault": c.fault, "ok": False, "trace": tr,
                            "detail": {"why": ["用例崩溃"]}})
    dt = (time.perf_counter() - t0) * 1000.0
    s = _summary(results)
    s["ms"] = round(dt, 1)
    s["label"] = label
    return s, results


def _determinism(cases, rounds=2):
    """同一批用例跑 rounds 次，逐案比对轨迹哈希（轨迹里不含墙钟，只含决策事实）。"""
    digests = []
    for _ in range(rounds):
        row = []
        for c in cases:
            r = run_case(c)
            row.append((c.cid, r["trace"].digest()))
        digests.append(row)
    base = digests[0]
    diffs = [i for i, other in enumerate(digests[1:], 1) if other != base]
    return {"rounds": rounds, "cases": len(base), "identical": not diffs,
            "digests": [d for _, d in base][:5]}


def _mutation_check(cases):
    """变异体自检：把判据依赖的实现故意改错，矩阵必须变红。

    这里改 `rk._needs_fallback` 恒返回 False —— 若矩阵仍然全绿，说明 A 层断言没牙。
    """
    import dgtf_super_agent.src.route_kernel as rk
    orig = rk._needs_fallback
    killed = 0
    try:
        rk._needs_fallback = lambda snap: False
        for c in cases[:24]:
            r = run_case(c)
            if not r["ok"]:
                killed += 1
    finally:
        rk._needs_fallback = orig
    return {"mutant": "needs_fallback→False", "cases": min(24, len(cases)),
            "killed": killed, "has_teeth": killed > 0}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Super Agent 仿真台")
    ap.add_argument("--selftest", action="store_true", help="小样本自检 + 确定性复跑")
    ap.add_argument("--matrix", action="store_true", help="跑完整矩阵")
    ap.add_argument("--loop", action="store_true", help="只跑自主循环状态机矩阵")
    ap.add_argument("--seeds", default="1,2,3,4", help="逗号分隔的种子")
    ap.add_argument("--json-out", default="", help="报告输出路径")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 条（调试用）")
    a = ap.parse_args(argv)

    seeds = tuple(int(x) for x in str(a.seeds or "1").split(",") if str(x).strip())
    routing = build_routing_matrix(seeds)
    answer = build_answer_matrix(seeds[:2])

    if not (a.selftest or a.matrix):
        a.selftest = True

    report = {"sim_version": "0.1.0", "seeds": list(seeds), "rounds": []}

    if a.selftest:
        s, _ = _run(routing[:40], "A-mini")
        report["rounds"].append(s)
        s2, _ = _run(answer, "B-answer")
        report["rounds"].append(s2)
        report["determinism"] = _determinism(routing[:40] + answer, rounds=2)
        report["mutation"] = _mutation_check(routing)

    if a.loop:
        loop_cases = build_loop_matrix()
        t0 = time.perf_counter()
        res = [run_loop_case(c) for c in loop_cases]
        bad = [r for r in res if not r["ok"]]
        report["rounds"].append({"label": "L-loop", "total": len(res),
                                 "passed": len(res) - len(bad), "failed": len(bad),
                                 "ms": round((time.perf_counter() - t0) * 1000.0, 1),
                                 "failures": [{"cid": r["cid"], "why": r["detail"]["why"]}
                                              for r in bad][:10]})

    if a.matrix:
        cases = routing + answer
        if a.limit:
            cases = cases[:a.limit]
        s, _ = _run(cases, "A+B-full")
        report["rounds"].append(s)
        report["determinism"] = _determinism(cases, rounds=2)
        report["mutation"] = _mutation_check(routing)

    for r in report["rounds"]:
        print("%-10s cases=%-5d passed=%-5d failed=%-3d %8.1fms"
              % (r["label"], r["total"], r["passed"], r["failed"], r["ms"]))
    if report.get("determinism"):
        d = report["determinism"]
        print("determinism: rounds=%d cases=%d identical=%s"
              % (d["rounds"], d["cases"], d["identical"]))
    if report.get("mutation"):
        m = report["mutation"]
        print("mutation: %s cases=%d killed=%d has_teeth=%s"
              % (m["mutant"], m["cases"], m["killed"], m["has_teeth"]))
    fails = [f for r in report["rounds"] for f in r.get("failures") or []]
    if fails:
        print("failures (前 10)：")
        for f in fails[:10]:
            print("  -", f.get("cid"), "|", str(f.get("why"))[:160])

    if a.json_out:
        p = Path(a.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("report ->", p)

    ok = all(r["failed"] == 0 for r in report["rounds"])
    det_ok = report.get("determinism", {}).get("identical", True)
    teeth_ok = report.get("mutation", {}).get("has_teeth", True)
    return 0 if (ok and det_ok and teeth_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
