#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stale isolated async runs are marked timeout, fresh ones untouched."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        from dgtf_app.async_runs import recover_stale
        d = Path(tempfile.mkdtemp())
        now = time.time()

        def put(name, data, age):
            p = d / (name + ".json")
            p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            os.utime(p, (now - age, now - age))
            return p

        stale = put("sa-stale", {"id": "sa-stale", "status": "queued"}, 600)
        fresh = put("sa-fresh", {"id": "sa-fresh", "status": "queued"}, 10)
        done = put("sa-done", {"id": "sa-done", "status": "done"}, 900)
        res = recover_stale(d, max_age=300, now=now)
        s = json.loads(stale.read_text(encoding="utf-8"))
        f = json.loads(fresh.read_text(encoding="utf-8"))
        dn = json.loads(done.read_text(encoding="utf-8"))
        check("async_recovery.scanned", res.get("scanned") == 3, res)
        check("async_recovery.stale_timeout",
              s.get("status") == "timeout" and s.get("error") == "stale_async_run",
              s)
        check("async_recovery.fresh_untouched", f.get("status") == "queued", f)
        check("async_recovery.done_untouched", dn.get("status") == "done", dn)
        check("async_recovery.count", res.get("recovered") == 1, res)
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
