#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Experience feedback updates quality and records rating."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        from dgtf_app import experience as ex
        tmp = Path(tempfile.mkdtemp()) / "journal.jsonl"
        ex.JOURNAL = tmp
        ex.record({"id": "fb1", "task": "反馈测试", "status": "done",
                   "final": "完成", "quality": 0.4})
        before = ex.recent(5)[0].get("quality")
        r = ex.feedback("fb1", 5, "很准确")
        after = ex.recent(5)[0].get("quality")
        check("feedback.ok", r.get("ok") is True and r.get("rating") == 5, r)
        check("feedback.quality_up", float(after) > float(before),
              {"before": before, "after": after})
        check("feedback.count", int(r.get("feedback_count") or 0) == 1, r)
        bad = ex.feedback("fb1", 99)
        check("feedback.clamp_rating", bad.get("ok") is True
              and int(bad.get("rating") or 0) == 5, bad)
        missing = ex.feedback("missing", 3)
        check("feedback.missing", missing.get("ok") is False
              and missing.get("error") == "run_not_found", missing)
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
