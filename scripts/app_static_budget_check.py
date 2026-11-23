# -*- coding: utf-8 -*-
"""Static asset size/latency budget for the App UI."""
from __future__ import annotations

import argparse
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "app_static_budget_latest.json"


def _token():
    return (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(OUT))
    a = ap.parse_args()
    t = _token(); ctx = ssl._create_unverified_context(); base = "https://127.0.0.1:8765"
    budgets = {"/static/app.js": 1_400_000, "/static/style.css": 400_000,
               "/static/index.html": 160_000}
    results = []
    ok = True
    for path, max_bytes in budgets.items():
        t0 = time.time()
        try:
            with urllib.request.urlopen(base + path + "?t=" + t, context=ctx, timeout=30) as r:
                data = r.read(); ms = round((time.time() - t0) * 1000, 1)
            good = len(data) <= max_bytes and ms <= 500
            ok = ok and good
            results.append({"path": path, "ok": good, "bytes": len(data),
                            "max_bytes": max_bytes, "ms": ms})
        except Exception as exc:  # noqa: BLE001
            ok = False
            results.append({"path": path, "ok": False, "error": str(exc)[:160]})
    out = {"schema": "dgtf.app_static_budget.v1", "ok": ok,
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "checks": results}
    Path(a.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
