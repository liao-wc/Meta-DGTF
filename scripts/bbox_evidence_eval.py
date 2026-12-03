# -*- coding: utf-8 -*-
"""BBox evidence consistency unit checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBS = [{"answer": "bbox: x=116.0, y=208.0, width=93.0, height=23.0"}]
CASES = [
    ("x=116.0, y=208.0, width=93.0, height=23.0", True),
    ("x=116.0, y=208.0, width=23.0, height=93.0", False),
    ("bbox (1,2,3,4)", False),
    ("no bbox here", True),
    ("bbox (116,208,93,23)", True),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for answer, expect in CASES:
        r = al._bbox_evidence(answer, SUBS)
        rows.append({"answer": answer, "expect": expect,
                     "ok": bool(r.get("ok")) == expect,
                     "result_ok": r.get("ok"), "missing": r.get("missing")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.bbox_evidence.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "bbox_evidence_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
