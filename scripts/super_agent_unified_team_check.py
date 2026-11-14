# -*- coding: utf-8 -*-
"""统一总控团队验收（独立分片）：团队并行 + 组件自愈。"""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import super_agent_unified_check as base  # noqa: E402


def main():
    result = {"ok": False}
    team = (base.post("/api/super_agent/unified/run", {
        "task": "请只读检查并只回复：统一团队验收通过", "mode": "team"}) or {}).get("run") or {}
    done = (base.wait_queue(team.get("queue_id"), 1800)
            if str(team.get("queue_id") or "")
            else base.wait_run(team.get("id"), 1800))
    result["team"] = {"start_kind": team.get("kind"),
                      "status": done.get("status"),
                      "final": done.get("final"),
                      "four_party": bool((done.get("four_loop") or {}).get("four_party"))}
    heal = base.post("/api/super_agent/unified/heal", {}) or {}
    result["heal"] = {"ok": bool(heal.get("ok")),
                      "components": heal.get("components")}
    result["ok"] = bool(
        result["team"]["start_kind"] == "team"
        and result["team"]["status"] == "done"
        and "统一团队验收通过" in str(result["team"]["final"])
        and result["team"]["four_party"]
        and result["heal"]["ok"]
        and bool((result["heal"].get("components") or {}).get("dsh")))
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
