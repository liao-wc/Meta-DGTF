# -*- coding: utf-8 -*-
"""Write lock exponential backoff and retry cap checks."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/write_backoff_test.txt"
P = ROOT / REL
LOCK = P.with_name(P.name + ".agent.lock")
PY = sys.executable


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    for x in (P, LOCK):
        x.unlink(missing_ok=True)
    rows = []
    t0 = time.time()
    h = subprocess.Popen([PY, "-c",
        "import os,time;from pathlib import Path;"
        "p=Path(r'%s');p.write_text('%d 1.0 1.0'%%os.getpid());"
        "time.sleep(0.25);p.unlink(missing_ok=True);"
        "time.sleep(0.2)" % (LOCK, 0)], cwd=str(ROOT),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for _ in range(80):
            if LOCK.is_file():
                break
            time.sleep(0.02)
        r1 = al._exec_tool("write_file", {"path": REL, "content": "BF",
                                          "lock_retry": 10,
                                          "lock_retry_wait_s": 0.01})
        rows.append({"case": "backoff_success", "ok": bool(r1.get("ok")),
                     "result": r1})
        rows.append({"case": "content_ok",
                     "ok": P.read_text(encoding="utf-8") == "BF"})
    finally:
        try:
            h.kill()
        except Exception:
            pass
        LOCK.unlink(missing_ok=True)
    dummy = subprocess.Popen([PY, "-c", "import time;time.sleep(60)"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        ct = al._proc_create_time(dummy.pid) or 0
        LOCK.write_text("%d %.3f 1.0" % (dummy.pid, ct), encoding="utf-8")
        t1 = time.time()
        r2 = al._exec_tool("write_file", {"path": REL, "content": "X",
                                          "lock_retry": 5,
                                          "lock_retry_wait_s": 0.01})
        dt = time.time() - t1
        rows.append({"case": "retry_capped",
                     "ok": (not r2.get("ok") and
                            r2.get("error") == "write_locked" and
                            dt < 3.0),
                     "elapsed_s": round(dt, 2), "result": r2})
    finally:
        try:
            dummy.kill()
            dummy.wait(timeout=5)
        except Exception:
            pass
        LOCK.unlink(missing_ok=True)
    for x in (P, LOCK):
        x.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.write_backoff.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "write_backoff_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
