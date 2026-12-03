#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Cloud 402 / low-balance drill without spending real balance.

Injects remote_balance.check_balance results and verifies:
  - usable=False (402/owed) -> remote unavailable, balanced chain excludes it
  - low_balance=True -> remote unavailable by default, allowed with ctx flag
  - usable=None (probe failure) -> remote remains available (no false kill)

Writes docs/reports/cloud_402_drill_<ts>.json and exits 0 only if all pass.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import remote_balance as rb  # noqa: E402
from dgtf_engine.sa.backend_dispatch import plan  # noqa: E402
from dgtf_engine.sa.backend_impls import (  # noqa: E402
    RemoteBackend, build_registry)

CASES = []


def check(name, cond, detail=""):
    CASES.append({"name": name, "ok": bool(cond),
                  "detail": str(detail)[:400]})
    return bool(cond)


def main() -> int:
    orig = rb.check_balance
    results = []
    try:
        # 1) explicit 402 / owed
        rb.check_balance = lambda *a, **kw: {
            "usable": False, "from_cache": False, "amount_cny": 0.0,
            "low_balance": True, "threshold_cny": 1.0,
            "probe": {"error": "http_402"}}
        rb_ = RemoteBackend()
        ok, why = rb_.available({})
        check("owed.remote_unavailable", not ok, why)
        p = plan("你好", {"budget_mode": "balanced"}, build_registry({}))
        check("owed.remote_not_in_chain", "remote" not in p.get("chain", []),
              p.get("chain", [])[:6])

        # 2) low balance with explicit override
        rb.check_balance = lambda *a, **kw: {
            "usable": True, "from_cache": False, "amount_cny": 0.5,
            "low_balance": True, "threshold_cny": 1.0, "probe": {}}
        ok, why = RemoteBackend().available({})
        check("low.remote_unavailable", not ok, why)
        ok2, why2 = RemoteBackend().available({"allow_low_balance": True})
        check("low.override_available", ok2, why2)

        # 3) unknown probe must not be treated as owed
        rb.check_balance = lambda *a, **kw: {
            "usable": None, "from_cache": False, "amount_cny": None,
            "low_balance": False, "threshold_cny": 1.0,
            "probe": {"error": "timeout"}}
        ok3, why3 = RemoteBackend().available({})
        check("unknown.not_killed", ok3, why3)
        check("cases.all", all(c["ok"] for c in CASES))
    finally:
        rb.check_balance = orig
    out = {"schema": "meta_dgtf.cloud_402_drill.v1",
           "ok": all(c["ok"] for c in CASES), "cases": CASES,
           "note": "injected results; no real API calls and no balance spent",
           "at": time.time()}
    dst = ROOT / "docs" / "reports" / ("cloud_402_drill_%s.json"
                                       % time.strftime("%Y%m%d_%H%M%S"))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "pass": sum(1 for c in CASES if c["ok"]),
                      "fail": sum(1 for c in CASES if not c["ok"]),
                      "report": str(dst)}, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
