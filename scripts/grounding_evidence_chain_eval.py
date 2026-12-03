# -*- coding: utf-8 -*-
"""Grounding verification evidence-chain unit checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = [
    ("no_steps", [], True),
    ("ground_verified", [{"tool": "vision_ground",
                          "result": {"verified": True}}], True),
    ("ground_unverified", [{"tool": "vision_ground",
                            "result": {"verified": False}}], False),
    ("bbox_match", [{"tool": "vision_verify_bbox",
                     "result": {"match": True}}], True),
    ("bbox_mismatch", [{"tool": "vision_verify_bbox",
                        "result": {"match": False}}], False),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []
    t0 = time.time()
    for name, steps, expect in CASES:
        got = al._grounding_verified_ok(steps)
        rows.append({"case": name, "ok": bool(got) == expect,
                     "expect": expect, "got": bool(got)})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.grounding_evidence_chain.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "grounding_evidence_chain_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
