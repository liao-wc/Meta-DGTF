# -*- coding: utf-8 -*-
"""Check multi-child unify preserves exact replies (11-layer team engine)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.arch import team_engine


def main() -> int:
    result = team_engine.unify("检查", [
        {"session_name": "子1", "answer": "OK"},
        {"session_name": "子2", "answer": "OK"},
    ])
    ok = bool(result.get("governance", {}).get("preserved_exact"))
    out = {"ok": ok, "result": result,
           "schema": "meta_dgtf.super_agent.team_unify_check.v1"}
    p = ROOT / "docs" / "super_agent_team_unify_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
