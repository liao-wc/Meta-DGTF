# -*- coding: utf-8 -*-
"""Deterministic quality rubric calibration (synthetic cases + one pack)."""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.native import quality  # noqa: E402


def main() -> int:
    cases = {
        "good_native": {"answer": "结论与条件：" + "这是完整答案。" * 20,
                        "closure": {"decision": "d", "actions": [1],
                                    "not_do": [1], "residual_risks": [1],
                                    "provenance": ["p"]},
                        "results": {k: {"artifacts": {"citations": ["c"]}}
                                    for k in ("0", "1", "both", "all")},
                        "frames": {"root_done": True}, "status": "done"},
        "process_text": {"answer": "我先读取文件，然后执行", "closure": {},
                         "results": {}, "frames": {"root_done": False},
                         "status": "blocked"},
        "empty": {"answer": "", "closure": {}, "results": {},
                  "frames": {}, "status": "blocked"},
    }
    rows = {k: quality.score_native(v) for k, v in cases.items()}
    packs = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                   key=lambda x: Path(x).stat().st_mtime, reverse=True)
    for f in packs:
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:
            continue
        if d.get("answer_summary"):
            rows["production_pack"] = quality.score_pack(d)
            break
    p = ROOT / "docs" / "reports" / "quality_calibration_r10.json"
    p.write_text(json.dumps({"schema": "meta_dgtf.native.quality_calibration.v1",
                             "rows": rows}, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    print(json.dumps({k: (v["score"], v["grade"]) for k, v in rows.items()},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
