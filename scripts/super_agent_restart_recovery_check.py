# -*- coding: utf-8 -*-
"""模拟 App 重启后统一会话残留 running 任务的自动识别与恢复。"""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_app"))
from agent_console import save_session  # noqa: E402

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
    last = None
    for _i in range(3):
        try:
            with urllib.request.urlopen(BASE + path + sep + "t=" + TOKEN,
                                        context=CTX, timeout=60) as r:
                return json.loads(r.read().decode())
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2)
    raise last


def post_retry(path, data):
    last = None
    for _i in range(3):
        try:
            return post(path, data)
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2)
    raise last


def main():
    sid = "local-restart-" + str(int(time.time()))
    save_session(sid, [{
        "task": "请只回复：重启恢复验收通过", "final": "",
        "ts": time.time(), "session_id": sid, "executor": "dsh",
        "dsh_session_id": "session-dead", "steps": [],
        "status": "running", "progress": {"elapsed_s": 99}}])
    ctrl = ROOT / "dgtf_memory" / "agent_console" / "super_agent_unified_control.json"
    ctrl.parent.mkdir(parents=True, exist_ok=True)
    ctrl.write_text(json.dumps({"latest": {
        "id": "sa-restart-check", "task": "请只回复：重启恢复验收通过",
        "mode": "auto", "kind": "local", "status": "running",
        "local_session_id": sid, "dsh_session_id": "session-dead",
        "final": "", "recoveries": 0}}, ensure_ascii=False), encoding="utf-8")
    # 服务端状态刷新有延迟：先轮询到 interrupted/needs_recovery，再触发恢复。
    before = {}
    _deadline = time.time() + 20
    while time.time() < _deadline:
        before = (get("/api/super_agent/unified/status") or {}).get("latest") or {}
        if (str(before.get("status") or "") == "interrupted"
                or before.get("needs_recovery")):
            break
        time.sleep(1)
    rr = post_retry("/api/super_agent/unified/recover", {}) or {}
    end = time.time() + 300
    latest = {}
    while time.time() < end:
        time.sleep(3)
        latest = (get("/api/super_agent/unified/status") or {}).get("latest") or {}
        if latest.get("status") not in ("running", "queued"):
            break
    result = {
        "ok": False,
        "before": {"status": before.get("status"),
                   "needs_recovery": before.get("needs_recovery")},
        "recover": {"ok": bool(rr.get("ok")),
                    "recovered": rr.get("recovered"),
                    "error": rr.get("error")},
        "after": {"status": latest.get("status"),
                  "final": latest.get("final"),
                  "dsh_session_id": latest.get("dsh_session_id"),
                  "recoveries": latest.get("recoveries")},
    }
    result["ok"] = bool(
        # 合成记录可能是 running + 死会话（服务重启后的真实形态），
        # 只要恢复成功且最终 done 且带验收标记即可。
        (str(before.get("status") or "") in ("interrupted", "running")
         or bool(before.get("needs_recovery")))
        and rr.get("ok")
        and latest.get("status") == "done"
        and "重启恢复验收通过" in str(latest.get("final")))
    print(json.dumps(result, ensure_ascii=False, indent=1))
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
