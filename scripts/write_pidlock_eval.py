# -*- coding: utf-8 -*-
"""Write lock owner-dead detection checks."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/write_pidlock_test.txt"
P = ROOT / REL
LOCK = P.with_name(P.name + ".agent.lock")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    for x in (P, LOCK):
        x.unlink(missing_ok=True)
    rows = []
    t0 = time.time()
    LOCK.write_text("999999 1.0", encoding="utf-8")
    r1 = al._exec_tool("write_file", {"path": REL, "content": "A"})
    rows.append({"case": "dead_owner_recovered",
                 "ok": bool(r1.get("ok")) and
                       bool(r1.get("owner_dead_recovered")),
                 "result": r1})
    dummy = subprocess.Popen([sys.executable, "-c",
                              "import time;time.sleep(60)"],
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        LOCK.write_text("%d 1.0" % dummy.pid, encoding="utf-8")
        old = time.time() - 3600
        os.utime(LOCK, (old, old))
        r2 = al._exec_tool("write_file", {"path": REL, "content": "B"})
        rows.append({"case": "alive_owner_blocks_even_old",
                     "ok": (not r2.get("ok") and
                            r2.get("error") == "write_locked" and
                            r2.get("owner_alive") is True),
                     "result": r2})
    finally:
        try:
            dummy.terminate()
            dummy.wait(timeout=5)
        except Exception:
            dummy.kill()
    LOCK.unlink(missing_ok=True)
    r3 = al._exec_tool("write_file", {"path": REL, "content": "C"})
    rows.append({"case": "normal_write",
                 "ok": bool(r3.get("ok")) and not LOCK.exists()})
    P.unlink(missing_ok=True)
    LOCK.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.write_lock_pid.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "write_pidlock_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
