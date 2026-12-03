# -*- coding: utf-8 -*-
"""Ecosystem soak: repeated health check + safe repair; for nightly use."""
from __future__ import annotations
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycles", type=int, default=3)
    ap.add_argument("--interval", type=float, default=300.0)
    ap.add_argument("--skip-repair", action="store_true")
    a = ap.parse_args(argv)
    from dgtf_super_agent.src import ecosystem
    from dgtf_engine.sa import chat_orchestrator as co
    rows = []
    ok_all = True
    for i in range(max(1, int(a.cycles))):
        t0 = time.time()
        g = ecosystem.build_graph()
        b = g.get("balance") or {}
        row = {"cycle": i + 1, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "score": b.get("score"), "status": b.get("status"),
               "critical_ok": b.get("critical_ok"),
               "pending": b.get("pending"),
               "anomalies": b.get("anomalies")}
        if not b.get("critical_ok"):
            ok_all = False
        if not a.skip_repair and str(b.get("status")) != "balanced":
            try:
                r = co.try_local_task("生态修复")
                row["repair_ok"] = bool(r and r.get("ok"))
                row["repair_executed"] = len((r or {}).get("executed") or [])
            except Exception as exc:
                row["repair_error"] = "%s: %s" % (
                    type(exc).__name__, str(exc)[:160])
        try:
            _cd = co.try_local_task("冷静期扫描")
            row["cooling_finalized"] = len((_cd or {}).get("finalized") or [])
            row["cooling_waiting"] = len((_cd or {}).get("waiting") or [])
        except Exception:
            row["cooling_error"] = True
        row["elapsed_ms"] = round((time.time() - t0) * 1000, 1)
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
        if i + 1 < int(a.cycles) and a.interval > 0:
            time.sleep(float(a.interval))
    out = ROOT / "docs" / "reports" / ("ecosystem_soak_" +
                                       time.strftime("%Y%m%d_%H%M%S") + ".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"schema": "dgtf.ecosystem_soak.v1",
                               "cycles": rows}, ensure_ascii=False,
                              indent=1) + "\n", encoding="utf-8")
    print("SOAK_EVIDENCE", out.relative_to(ROOT))
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
