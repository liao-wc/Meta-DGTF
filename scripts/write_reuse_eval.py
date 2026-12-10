# -*- coding: utf-8 -*-
"""Write lock pid-reuse (create_time) checks."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/write_reuse_test.txt"
P = ROOT / REL
LOCK = P.with_name(P.name + ".agent.lock")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    for x in (P, LOCK):
        x.unlink(missing_ok=True)
    rows = []
    t0 = time.time()
    dummy = subprocess.Popen([sys.executable, "-c",
                              "import time;time.sleep(60)"],
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        # live pid but fake start time => reuse detected
        LOCK.write_text("%d 1.0 1.0" % dummy.pid, encoding="utf-8")
        old = time.time() - 7200
        os.utime(LOCK, (old, old))
        r1 = al._exec_tool("write_file", {"path": REL, "content": "A"})
        rows.append({"case": "reuse_recovered",
                     "ok": bool(r1.get("ok")) and
                           bool(r1.get("owner_dead_recovered")) is False,
                     "result": r1})
    finally:
        try:
            dummy.terminate()
            dummy.wait(timeout=5)
        except Exception:
            dummy.kill()
    LOCK.write_text("%d %.3f 1.0" % (
        os.getpid(), al._proc_create_time(os.getpid()) or 0),
        encoding="utf-8")
    os.utime(LOCK, (old, old))
    r2 = al._exec_tool("write_file", {"path": REL, "content": "B"})
    rows.append({"case": "same_process_blocks",
                 "ok": (not r2.get("ok") and r2.get("error") == "write_locked"
                        and bool(r2.get("same_process"))),
                 "result": r2})
    LOCK.write_text("999999 1.0 1.0", encoding="utf-8")
    os.utime(LOCK, (old, old))
    r3 = al._exec_tool("write_file", {"path": REL, "content": "C"})
    rows.append({"case": "dead_owner_recovered",
                 "ok": bool(r3.get("ok")) and
                       bool(r3.get("owner_dead_recovered")),
                 "result": r3})
    LOCK.unlink(missing_ok=True)
    r4 = al._exec_tool("write_file", {"path": REL, "content": "D"})
    rows.append({"case": "normal_write", "ok": bool(r4.get("ok"))})
    P.unlink(missing_ok=True)
    LOCK.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.write_lock_reuse.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "write_reuse_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
