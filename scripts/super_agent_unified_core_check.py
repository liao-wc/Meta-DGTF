# -*- coding: utf-8 -*-
"""统一总控核心验收（不含团队）：App 接管 + 本地执行 + 自愈 + 流恢复 + 恢复。"""
import json
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import super_agent_unified_check as base  # noqa: E402


def main():
    result = {"ok": False}
    action = (base.post("/api/super_agent/unified/run", {
        "task": "打开 Super Agent 配置", "mode": "auto"}) or {}).get("run") or {}
    result["app_action"] = {"kind": action.get("kind"),
                            "status": action.get("status"),
                            "target": (action.get("action") or {}).get("target")}
    def _run_local():
        run = (base.post("/api/super_agent/unified/run", {
            "task": "请只回复：统一总控验收通过", "mode": "auto"}) or {}).get("run") or {}
        done = base.wait_run(run.get("id"), 600)
        return run, done

    local, local_done = _run_local()
    if str(local_done.get("status")) != "done" or not str(local_done.get("final") or ""):
        # 并发会话重启/排队会让本地运行超时：重试一次。
        local, local_done = _run_local()
    result["local"] = {"start_kind": local.get("kind"),
                       "status": local_done.get("status"),
                       "final": local_done.get("final")}
    heal = base.post("/api/super_agent/unified/heal", {}) or {}
    result["heal"] = {"ok": bool(heal.get("ok")),
                      "components": heal.get("components")}
    _sess = base.post("/api/dsh/sessions/new", {}) or {}
    _sid = str(_sess.get("session_id") or "")
    _srec = base.post("/api/dsh/stream/recover", {
        "session_id": _sid, "task": "请只回复：流恢复验收"}) if _sid else {}
    result["stream_recovery"] = {"ok": bool(_srec.get("ok")),
                                 "accepted": bool(_srec.get("accepted"))}
    sys.path.insert(0, str(base.ROOT / "dgtf_app"))
    from agent_console import save_session as _save
    rid = "local-recover-core-" + str(int(time.time()))
    _save(rid, [{"task": "请只回复：统一自愈验收通过", "final": "执行中断",
                 "ts": time.time(), "session_id": rid, "executor": "dsh",
                 "dsh_session_id": "session-dead", "steps": [],
                 "status": "interrupted"}])
    ctrl = base.ROOT / "dgtf_memory" / "agent_console" / "super_agent_unified_control.json"
    ctrl.write_text(json.dumps({"latest": {
        "id": "sa-recover-core", "task": "请只回复：统一自愈验收通过",
        "mode": "auto", "kind": "local", "status": "interrupted",
        "local_session_id": rid, "dsh_session_id": "session-dead",
        "final": "执行中断", "recoveries": 0}}, ensure_ascii=False),
        encoding="utf-8")
    before = (base.get("/api/super_agent/unified/status") or {}).get("latest") or {}
    rr = base.post("/api/super_agent/unified/recover", {}) or {}
    rec = base.wait_latest(150)
    result["recovery"] = {"needs_recovery_before": bool(before.get("needs_recovery")),
                          "recover_ok": bool(rr.get("ok")),
                          "status": rec.get("status"),
                          "final": rec.get("final")}
    result["ok"] = bool(
        result["app_action"]["kind"] == "app_action"
        and result["app_action"]["status"] == "done"
        and result["local"]["start_kind"] == "local"
        and result["local"]["status"] == "done"
        and "统一总控验收通过" in str(result["local"]["final"])
        and result["recovery"]["needs_recovery_before"]
        and result["recovery"]["recover_ok"]
        and result["recovery"]["status"] == "done"
        and "统一自愈验收通过" in str(result["recovery"]["final"])
        and result["heal"]["ok"]
        and bool((result["heal"].get("components") or {}).get("dsh"))
        and result["stream_recovery"]["ok"]
        and result["stream_recovery"]["accepted"])
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
