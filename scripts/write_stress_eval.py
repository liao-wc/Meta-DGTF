# -*- coding: utf-8 -*-
"""20-thread write contention stress (5 trials)."""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/write_stress_test.txt"
P = ROOT / REL
LOCK = P.with_name(P.name + ".agent.lock")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for trial in range(5):
        P.unlink(missing_ok=True)
        LOCK.unlink(missing_ok=True)
        contents = ["S%d-%02d" % (trial, i) for i in range(20)]

        def task(i):
            try:
                r = al._exec_tool("write_file", {"path": REL,
                                                 "content": contents[i]})
                return {"ok": bool(r.get("ok")), "error": r.get("error")}
            except Exception as exc:
                return {"ok": False, "error": "exception:" + str(exc)[:60]}

        with ThreadPoolExecutor(max_workers=20) as ex:
            res = list(ex.map(task, range(20)))
        succ = sum(1 for x in res if x["ok"])
        text = P.read_text(encoding="utf-8") if P.is_file() else ""
        errs = [x.get("error") for x in res if not x["ok"]]
        ok = (1 <= succ <= 20 and text in contents and
              not LOCK.exists() and
              all(e == "write_locked" for e in errs))
        rows.append({"trial": trial, "ok": ok, "successes": succ,
                     "final": text, "errors_unique": sorted(set(errs))})
    P.unlink(missing_ok=True)
    LOCK.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.write_stress.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "threads": 20, "trials": 5,
           "n": len(rows), "pass": passed,
           "successes": [r["successes"] for r in rows],
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "write_stress_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "successes": out["successes"], "out": str(fp)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
