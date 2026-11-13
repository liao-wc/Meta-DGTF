#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit acceptance: team sources are exposed to the unified chat view."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        from dgtf_app.team_sources import apply_team_view
        view = apply_team_view({"status": "done", "final": "答案"}, {
            "children_done": 3,
            "elapsed_s": 42.5,
            "children": [{"name": "子1"}],
            "sources": [
                {"session_name": "子1", "session_id": "s1",
                 "answer_preview": "子1摘要"},
                {"session_name": "子2", "session_id": "s2",
                 "answer_preview": "子2摘要"},
            ],
        })
        check("team_sources.children", view.get("children_done") == 3, view)
        check("team_sources.sources", len(view.get("sources") or []) == 2,
              view.get("sources"))
        check("team_sources.preview",
              (view["sources"][0].get("answer_preview") == "子1摘要"),
              view["sources"][0])
        check("team_sources.elapsed", view.get("elapsed_s") == 42.5, view)
        check("team_sources.keep_final", view.get("final") == "答案", view)
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
