#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Experience journal: record, dedupe, recall and prompt injection."""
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
        check("experience.record_done",
              ex.record({"id": "r1", "task": "架构与测试评审",
                         "status": "done", "final": "架构测试通过"}),
              {"path": str(tmp)})
        check("experience.record_error",
              ex.record({"id": "r2", "task": "发布风险检查",
                         "status": "error", "final": "发布失败：配置缺失"}),
              {})
        check("experience.dedupe",
              ex.record({"id": "r1", "task": "架构与测试评审",
                         "status": "done", "final": "重复"}) is False,
              "same id must not append twice")
        _rows = ex.recent(10)
        check("experience.quality",
              bool(_rows) and all(float(r.get("quality") or 0) > 0 for r in _rows),
              [(r.get("id"), r.get("quality")) for r in _rows])
        _st = ex.stats()
        check("experience.stats", _st.get("total") == 2
              and float(_st.get("avg_quality") or 0) > 0, _st)
        hits = ex.recall("架构测试评审", 3)
        check("experience.recall", bool(hits)
              and hits[0].get("id") == "r1", hits[:1])
        block = ex.prompt_block("架构测试评审")
        check("experience.prompt", "历史经验" in block
              and "架构与测试评审" in block, block[:300])
        missing = ex.recall("完全无关的主题量子计算机", 3)
        check("experience.no_false_hit", not missing, missing[:1])
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:300]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
