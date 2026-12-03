# -*- coding: utf-8 -*-
"""write_file agent-level exclusive lock checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/write_lock_test.txt"
P = ROOT / REL
LOCK = P.with_name(P.name + ".agent.lock")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    P.unlink(missing_ok=True)
    LOCK.unlink(missing_ok=True)
    rows = []
    t0 = time.time()
    LOCK.write_text("held", encoding="utf-8")
    r1 = al._exec_tool("write_file", {"path": REL, "content": "A"})
    rows.append({"case": "locked_blocks", "ok": (not r1.get("ok") and
                 r1.get("error") == "write_locked"), "result": r1})
    rows.append({"case": "file_not_written", "ok": not P.exists()})
    LOCK.unlink(missing_ok=True)
    r2 = al._exec_tool("write_file", {"path": REL, "content": "B"})
    rows.append({"case": "after_unlock_ok", "ok": bool(r2.get("ok")) and
                 P.read_text(encoding="utf-8") == "B"})
    rows.append({"case": "lock_released", "ok": not LOCK.exists()})
    P.unlink(missing_ok=True)
    LOCK.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.write_lock.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "write_lock_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
