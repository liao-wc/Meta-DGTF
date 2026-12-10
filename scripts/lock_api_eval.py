# -*- coding: utf-8 -*-
"""lock_status / clean_lock tools checks."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/lock_api_test.txt"
P = ROOT / REL
LOCK = P.with_name(P.name + ".agent.lock")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    for x in (P, LOCK):
        x.unlink(missing_ok=True)
    rows = []
    t0 = time.time()
    s0 = al._exec_tool("lock_status", {"path": REL})
    rows.append({"case": "no_lock", "ok": bool(s0.get("ok")) and
                 s0.get("exists") is False, "result": s0})
    LOCK.write_text("999999 1.0 1.0", encoding="utf-8")
    s1 = al._exec_tool("lock_status", {"path": REL})
    rows.append({"case": "dead_lock_status",
                 "ok": bool(s1.get("exists")) and
                       s1.get("owner_alive") is False, "result": s1})
    dummy = subprocess.Popen([sys.executable, "-c",
                              "import time;time.sleep(60)"],
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        LOCK.write_text("%d 1.0 1.0" % dummy.pid, encoding="utf-8")
        c1 = al._exec_tool("clean_lock", {"path": REL})
        rows.append({"case": "alive_clean_refused",
                     "ok": (not c1.get("ok") and
                            c1.get("error") == "owner_alive"),
                     "result": c1})
        c2 = al._exec_tool("clean_lock", {"path": REL, "force": True})
        rows.append({"case": "force_clean_ok",
                     "ok": bool(c2.get("ok")) and not LOCK.exists(),
                     "result": c2})
    finally:
        try:
            dummy.terminate()
            dummy.wait(timeout=5)
        except Exception:
            dummy.kill()
    r = al._exec_tool("write_file", {"path": REL, "content": "OK"})
    rows.append({"case": "write_after_clean", "ok": bool(r.get("ok"))})
    P.unlink(missing_ok=True)
    LOCK.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.lock_api.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "lock_api_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
