# -*- coding: utf-8 -*-
"""_parse_bbox normalization/validation unit checks."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = [
    ('{"bbox_2d":[116,208,209,231],"label":"Submit"}',
     {"x": 116, "y": 208, "width": 93, "height": 23}),
    ('{"bbox_2d":[209,231,116,208],"label":"Submit"}',
     {"x": 116, "y": 208, "width": 93, "height": 23}),
    ('{"bbox_2d":[100,100,100,100],"label":"x"}', None),
    ('{"foo":1}', None),
]


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import vision
    rows = []
    t0 = time.time()
    for raw, expect in CASES:
        r = vision._parse_bbox(raw)
        if expect is None:
            ok = r is None
        else:
            got = (r or {}).get("bbox") or {}
            ok = all(abs(float(got.get(k, 0)) - expect[k]) < 1e-6
                     for k in ("x", "y", "width", "height"))
        rows.append({"raw": raw, "ok": ok,
                     "expect": expect, "got": (r or {}).get("bbox")})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.parse_bbox.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "parse_bbox_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
