# -*- coding: utf-8 -*-
"""write_file external-change protection checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/write_guard_test.txt"
P = ROOT / REL


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    P.unlink(missing_ok=True)
    rows = []
    t0 = time.time()
    r1 = al._exec_tool("write_file", {"path": REL, "content": "A"})
    rows.append({"case": "initial_write", "ok": bool(r1.get("ok")),
                 "result": r1})
    with P.open("a", encoding="utf-8") as f:
        f.write("EXT")
    r2 = al._exec_tool("write_file", {"path": REL, "content": "B"})
    ok2 = (not r2.get("ok") and
           r2.get("error") == "external_change_detected")
    rows.append({"case": "blocked_on_external", "ok": ok2,
                 "result": r2})
    text_after = P.read_text(encoding="utf-8")
    rows.append({"case": "content_preserved",
                 "ok": text_after == "AEXT", "text": text_after})
    r3 = al._exec_tool("write_file", {"path": REL, "content": "C",
                                      "force": True})
    ok3 = (bool(r3.get("ok")) and
           P.read_text(encoding="utf-8") == "C")
    rows.append({"case": "force_overwrite", "ok": ok3, "result": r3})
    P.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.write_guard.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "write_guard_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
