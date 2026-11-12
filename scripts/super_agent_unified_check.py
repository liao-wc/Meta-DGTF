# -*- coding: utf-8 -*-
"""统一 Super Agent 总控端到端验收：App 接管、单任务执行、团队并行。"""
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def post(path, data, timeout=60):
    req = urllib.request.Request(
        BASE + path + "?t=" + TOKEN, data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode())


def get(path):
    sep = "&" if "?" in path else "?"
    with urllib.request.urlopen(BASE + path + sep + "t=" + TOKEN,
                                context=CTX, timeout=30) as r:
        return json.loads(r.read().decode())


def wait_latest(deadline=180):
    end = time.time() + deadline
    latest = {}
    while time.time() < end:
        time.sleep(3)
        latest = (get("/api/super_agent/unified/status") or {}).get("latest") or {}
        if latest.get("status") not in ("running", "queued"):
            break
    return latest


def main():
    result = {"ok": False}
    action = (post("/api/super_agent/unified/run", {
        "task": "打开 Super Agent 配置", "mode": "auto"}) or {}).get("run") or {}
    result["app_action"] = {"kind": action.get("kind"),
                            "status": action.get("status"),
                            "target": (action.get("action") or {}).get("target")}
    local = (post("/api/super_agent/unified/run", {
        "task": "请只回复：统一总控验收通过", "mode": "auto"}) or {}).get("run") or {}
    local_done = wait_latest(150)
    result["local"] = {"start_kind": local.get("kind"),
                       "status": local_done.get("status"),
                       "final": local_done.get("final"),
                       "local_session_id": local_done.get("local_session_id")}
    team = (post("/api/super_agent/unified/run", {
        "task": "请只读检查并只回复：统一团队验收通过", "mode": "team"}) or {}).get("run") or {}
    team_done = wait_latest(240)
    result["team"] = {"start_kind": team.get("kind"),
                      "queue_id": team.get("queue_id"),
                      "status": team_done.get("status"),
                      "final": team_done.get("final")}
    result["ok"] = bool(
        result["app_action"]["kind"] == "app_action"
        and result["app_action"]["status"] == "done"
        and result["local"]["start_kind"] == "local"
        and result["local"]["status"] == "done"
        and "统一总控验收通过" in str(result["local"]["final"])
        and result["team"]["start_kind"] == "team"
        and result["team"]["status"] == "done"
        and "统一团队验收通过" in str(result["team"]["final"]))
    print(json.dumps(result, ensure_ascii=False, indent=1))
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
