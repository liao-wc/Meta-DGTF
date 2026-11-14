# -*- coding: utf-8 -*-
"""统一总控团队验收（独立分片）：团队并行 + 组件自愈。"""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import super_agent_unified_check as base  # noqa: E402


def _run_once():
    team = (base.post("/api/super_agent/unified/run", {
        "task": "请只读检查并只回复：统一团队验收通过", "mode": "team"}) or {}).get("run") or {}
    done = (base.wait_queue(team.get("queue_id"), 1800)
            if str(team.get("queue_id") or "")
            else base.wait_run(team.get("id"), 1800))
    # four_party 在运行状态（unified/status）里，队列行本身没有该字段。
    st = {}
    try:
        st = (base.get("/api/super_agent/unified/status") or {}).get("latest") or {}
    except Exception:  # noqa: BLE001
        st = {}
    # four_loop.four_party 是全局验收标记（读自 closed_loop/latest.json），
    # 即使 latest 已被并发会话覆盖，也可用当前状态里的 four_loop。
    return team, done, st


def main():
    result = {"ok": False}
    team, done, st = _run_once()
    four = bool((st.get("four_loop") or {}).get("four_party"))
    if not (str(done.get("status")) == "done" and four):
        # 并发会话重启 App 会丢运行记录：重试一次。
        team, done, st = _run_once()
        four = bool((st.get("four_loop") or {}).get("four_party"))
    result["team"] = {"start_kind": team.get("kind"),
                      "status": done.get("status"),
                      "final": done.get("final"),
                      "four_party": four}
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
