# -*- coding: utf-8 -*-
"""Concurrent write_file contention checks (5 threads x 3 trials)."""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/write_concurrency_test.txt"
P = ROOT / REL
LOCK = P.with_name(P.name + ".agent.lock")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for trial in range(3):
        P.unlink(missing_ok=True)
        LOCK.unlink(missing_ok=True)
        contents = ["T%d-W%d" % (trial, i) for i in range(5)]

        def task(i):
            try:
                r = al._exec_tool("write_file", {"path": REL,
                                                 "content": contents[i]})
                return {"ok": bool(r.get("ok")),
                        "error": r.get("error")}
            except Exception as exc:
                return {"ok": False, "error": "exception:" + str(exc)[:80]}

        with ThreadPoolExecutor(max_workers=5) as ex:
            res = list(ex.map(task, range(5)))
        succ = sum(1 for x in res if x["ok"])
        text = P.read_text(encoding="utf-8") if P.is_file() else ""
        errors = [x.get("error") for x in res if not x["ok"]]
        ok = (1 <= succ <= 5 and text in contents and not LOCK.exists() and
              all(e in (None, "write_locked") for e in errors))
        rows.append({"trial": trial, "ok": ok, "successes": succ,
                     "final_content": text, "errors": errors,
                     "lock_left": LOCK.exists()})
    P.unlink(missing_ok=True)
    LOCK.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.write_concurrency.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "write_concurrency_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
