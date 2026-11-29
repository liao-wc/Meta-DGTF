# -*- coding: utf-8 -*-
"""Long-run soak monitor for the existing autonomy daemon.

It deliberately does not start a second loop: it observes the real App
autonomy status, self-state, budget and audit chain at a fixed interval.
"""
from __future__ import annotations

import argparse
import json
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _get(path):
    tok = (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()
    sep = "&" if "?" in path else "?"
    req = urllib.request.Request("https://127.0.0.1:8765" + path + sep + "t=" + tok)
    with urllib.request.urlopen(req, context=ssl._create_unverified_context(),
                                timeout=30) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=120.0)
    ap.add_argument("--interval", type=float, default=30.0)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    total = max(1.0, float(args.minutes or 120) * 60.0)
    interval = max(2.0, float(args.interval or 30))
    out = Path(args.out) if args.out else (
        ROOT / "docs" / "reports" / ("self_soak_%s.json"
                                     % time.strftime("%Y%m%d_%H%M%S")))
    started = time.time()
    samples = []
    errors = 0
    errors_detail = []
    max_active = 0
    min_pending = 10 ** 9
    end = started + total
    def _take_sample():
        a = _get("/api/autonomy/status")
        s = _get("/api/self/status")
        g = (a.get("goals") or {})
        return {
            "t": round(time.time() - started, 1),
            "state": a.get("state"), "running": bool(a.get("running")),
            "pending": int(g.get("pending") or 0),
            "active": int(g.get("active") or 0),
            "failed": int(g.get("failed") or 0),
            "done": int(g.get("done") or 0),
            "budget": (s.get("state") or {}).get("budget", {}).get("used"),
            "journal": len(s.get("journal") or []),
        }

    while time.time() < end:
        row = None
        err = None
        for _try in range(2):
            try:
                row = _take_sample()
                if _try:
                    row["retried"] = True
                break
            except Exception as exc:  # noqa: BLE001
                err = exc
                if _try == 0:
                    time.sleep(2.0)
        if row is not None:
            max_active = max(max_active, int(row.get("active") or 0))
            min_pending = min(min_pending, int(row.get("pending") or 0))
            samples.append(row)
        else:
            errors += 1
            detail = {"t": round(time.time() - started, 1),
                      "error": "%s: %s" % (type(err).__name__,
                                           str(err)[:400])}
            errors_detail.append(detail)
            samples.append(detail)
        time.sleep(min(interval, max(0.1, end - time.time())))
    try:
        audit = _get("/api/self/status")
        _ = audit
        verify = _get("/api/super_agent/action_audit/verify")
    except Exception:
        verify = {"ok": False}
    storage_ok = False
    try:
        sp = subprocess.run(
            [sys.executable, str(ROOT / "scripts" /
                                  "storage_consistency_check.py")],
            cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120)
        storage_ok = sp.returncode == 0
    except Exception:  # noqa: BLE001
        storage_ok = False
    last = next((x for x in reversed(samples) if "failed" in x), {})
    first = next((x for x in samples if "failed" in x), {})
    res = {
        "schema": "dgtf.self_soak.v1",
        "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
        "duration_s": round(time.time() - started, 1),
        "requested_s": total, "interval_s": interval,
        "samples": len(samples), "errors": errors,
        "error_samples": errors_detail[-20:],
        "max_active": max_active, "min_pending": (None if min_pending == 10 ** 9 else min_pending),
        "failed_start": first.get("failed"), "failed_end": last.get("failed"),
        "failed_delta": ((last.get("failed") or 0) - (first.get("failed") or 0)
                         if first and last else None),
        "audit": verify,
        "storage_ok": storage_ok,
        "tail": samples[-10:],
        "ok": bool(errors <= max(1, len(samples) // 20)
                   and (max_active <= 3)
                   and verify.get("ok", False)
                   and storage_ok),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": res["ok"], "out": str(out),
                      "samples": res["samples"], "errors": res["errors"],
                      "failed_delta": res["failed_delta"],
                      "max_active": res["max_active"]}, ensure_ascii=True))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
