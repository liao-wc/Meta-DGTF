# -*- coding: utf-8 -*-
"""Deterministic evidence binding checks: file + target + unit."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TASK = "定位 buttons.png 的 “Submit”，坐标以像素表示"
MISS_TASK = "定位 missing_xyz_404.png 的 “Submit”，坐标以像素表示"
CASES = [
    (TASK, "buttons.png Submit center (162.5,219.5) px", True),
    (TASK, "buttons.png Cancel center (418.5,219.5) px", False),
    (TASK, "buttons.png Submit center (162.5,219.5)", False),
    (MISS_TASK, "buttons.png Submit center (162.5,219.5) px", False),
    (MISS_TASK, "missing_xyz_404.png 中的 “Submit” 不存在，无法给出像素坐标",
     True),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for i, (task, answer, expect) in enumerate(CASES):
        r = al._evidence_bind(task, answer)
        rows.append({"case": i, "task": task, "answer": answer,
                     "expect": expect, "ok": bool(r.get("ok")) == expect,
                     "result_ok": r.get("ok"), "errors": r.get("errors")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.evidence_bind.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "evidence_bind_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
