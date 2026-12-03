# -*- coding: utf-8 -*-
"""Configurable write lock timeout checks."""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/write_timeout_test.txt"
P = ROOT / REL
LOCK = P.with_name(P.name + ".agent.lock")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    for x in (P, LOCK):
        x.unlink(missing_ok=True)
    rows = []
    t0 = time.time()
    LOCK.write_text("held", encoding="utf-8")
    old = time.time() - 10
    os.utime(LOCK, (old, old))
    r1 = al._exec_tool("write_file", {"path": REL, "content": "A",
                                      "lock_timeout_s": 5})
    rows.append({"case": "short_timeout_recovers",
                 "ok": bool(r1.get("ok")) and
                       bool(r1.get("stale_lock_recovered")),
                 "result": r1})
    LOCK.write_text("held2", encoding="utf-8")
    os.utime(LOCK, (old, old))
    r2 = al._exec_tool("write_file", {"path": REL, "content": "B"})
    rows.append({"case": "default_blocks",
                 "ok": (not r2.get("ok") and
                        r2.get("error") == "write_locked" and
                        r2.get("timeout_s") == 600.0),
                 "result": r2})
    LOCK.unlink(missing_ok=True)
    r3 = al._exec_tool("write_file", {"path": REL, "content": "C"})
    rows.append({"case": "normal_write", "ok": bool(r3.get("ok"))})
    P.unlink(missing_ok=True)
    LOCK.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.write_lock_timeout.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "write_timeout_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
