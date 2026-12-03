# -*- coding: utf-8 -*-
"""read_file establishes baseline for external-change detection."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = "dgtf_memory/evals/work/read_baseline_test.txt"
P = ROOT / REL


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    P.unlink(missing_ok=True)
    P.write_text("ORIG", encoding="utf-8")
    rows = []
    t0 = time.time()
    rr = al._exec_tool("read_file", {"path": REL})
    rows.append({"case": "read_baseline", "ok": bool(rr.get("ok")),
                 "result": {k: rr.get(k) for k in ("ok", "path")}})
    with P.open("a", encoding="utf-8") as f:
        f.write("EXT")
    rw = al._exec_tool("write_file", {"path": REL, "content": "NEW"})
    ok_blocked = (not rw.get("ok") and
                  rw.get("error") == "external_change_detected")
    rows.append({"case": "blocked_after_external", "ok": ok_blocked,
                 "result": rw})
    rows.append({"case": "content_preserved",
                 "ok": P.read_text(encoding="utf-8") == "ORIGEXT",
                 "text": P.read_text(encoding="utf-8")})
    rf = al._exec_tool("write_file", {"path": REL, "content": "NEW",
                                      "force": True})
    rows.append({"case": "force_ok",
                 "ok": bool(rf.get("ok")) and
                       P.read_text(encoding="utf-8") == "NEW"})
    P.unlink(missing_ok=True)
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.read_baseline.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "read_baseline_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
