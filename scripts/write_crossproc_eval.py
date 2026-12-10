# -*- coding: utf-8 -*-
"""Cross-process write contention and killed-owner recovery."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/crossproc_test.txt"
P = ROOT / REL
LOCK = P.with_name(P.name + ".agent.lock")
PY = sys.executable


def clean():
    P.unlink(missing_ok=True)
    LOCK.unlink(missing_ok=True)


def child_write(content):
    code = ("import sys,json;"
            "sys.path.insert(0, r'%s');"
            "from dgtf_engine.sa import agent_loop as al;"
            "print(json.dumps(al._exec_tool('write_file',"
            "{'path': r'%s', 'content': %r})))" % (ROOT, REL, content))
    return subprocess.Popen([PY, "-c", code], cwd=str(ROOT),
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main():
    rows = []
    t0 = time.time()
    clean()
    ps = [child_write("CPA"), child_write("CPB")]
    outs = []
    for pr in ps:
        o, e = pr.communicate(timeout=90)
        outs.append((o or "") + (e or ""))
    succ = 0
    errs = []
    for text in outs:
        try:
            last = [x for x in text.strip().splitlines() if x.startswith("{")][-1]
            d = json.loads(last)
            if d.get("ok"):
                succ += 1
            else:
                errs.append(d.get("error"))
        except Exception:
            errs.append("parse")
    text = P.read_text(encoding="utf-8") if P.is_file() else ""
    ok1 = (1 <= succ <= 2 and text in ("CPA", "CPB") and
           not LOCK.exists() and all(e == "write_locked" for e in errs))
    rows.append({"case": "cross_process", "ok": ok1, "successes": succ,
                 "final": text, "errors": errs})
    clean()
    holder = subprocess.Popen([PY, "-c",
        "import os,time,sys;from pathlib import Path;"
        "p=Path(r'%s');p.write_text('%%d 1.0 1.0'%%os.getpid());"
        "time.sleep(60)" % LOCK], cwd=str(ROOT),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for _ in range(60):
            if LOCK.is_file():
                break
            time.sleep(0.1)
        holder.kill()
        holder.wait(timeout=10)
        sys.path.insert(0, str(ROOT))
        from dgtf_engine.sa import agent_loop as al
        r = al._exec_tool("write_file", {"path": REL, "content": "RECOVERED"})
        ok2 = (bool(r.get("ok")) and
               bool(r.get("owner_dead_recovered")) and
               (P.read_text(encoding="utf-8") == "RECOVERED") and
               not LOCK.exists())
        rows.append({"case": "killed_owner_recovery", "ok": ok2,
                     "result": r})
    finally:
        try:
            holder.kill()
        except Exception:
            pass
    clean()
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.write_crossprocess.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "write_crossproc_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
