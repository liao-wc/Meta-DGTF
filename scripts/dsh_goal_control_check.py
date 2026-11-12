# -*- coding: utf-8 -*-
"""验证 Super Agent 控制 DSH 目标暂停/恢复，以及 App 与 DSH 目标同步。"""
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def req(path, data=None, timeout=60):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    if data is None:
        r = urllib.request.Request(url, method="GET")
    else:
        r = urllib.request.Request(
            url, data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(r, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def run_cmd(sid, line):
    return req("/api/dsh/commands/execute", {"session_id": sid, "line": line})


def text_of(resp):
    return str(((resp.get("command") or {}).get("result") or {}).get("text") or "")


def main():
    out = {"ok": False}
    _st = (req("/api/dsh/app_state") or {}).get("state") or {}
    main_sid = str(_st.get("main_session_id") or "")
    out["main_session_id"] = main_sid
    if main_sid:
        try:
            req("/api/dsh/app_state/action", {
                "action": "select", "session_id": main_sid})
        except Exception:
            pass
    app0 = (req("/api/agent/goal").get("goal") or {})
    dsh0 = {}
    for _ in range(8):
        try:
            dsh0 = (req("/api/dsh/current/goal").get("goal") or {})
        except Exception:
            dsh0 = {}
        if str(dsh0.get("phase") or "") == "active":
            break
        time.sleep(1.0)
    out["before"] = {"app_phase": app0.get("phase"),
                     "dsh_phase": dsh0.get("phase"),
                     "binding": app0.get("binding_status"),
                     "objective": str(dsh0.get("objective") or "")[:80]}
    sess = (req("/api/dsh/sessions/new", {}) or {}).get("session_id") or ""
    out["test_session"] = sess
    steps = []
    try:
        r1 = run_cmd(sess, "/goal 目标控制验收")
        steps.append({"cmd": "/goal ...", "ok": bool(r1.get("ok")),
                      "text": text_of(r1)[:120]})
        r2 = run_cmd(sess, "/goal pause")
        steps.append({"cmd": "/goal pause", "ok": bool(r2.get("ok")),
                      "text": text_of(r2)[:120]})
        r3 = run_cmd(sess, "/goal resume")
        steps.append({"cmd": "/goal resume", "ok": bool(r3.get("ok")),
                      "text": text_of(r3)[:120]})
    finally:
        try:
            req("/api/dsh/sessions/" + sess + "/cancel", {})
        except Exception:
            pass
        if main_sid:
            try:
                req("/api/dsh/app_state/action", {
                    "action": "select", "session_id": main_sid})
            except Exception:
                pass
            time.sleep(0.8)
    app1 = (req("/api/agent/goal").get("goal") or {})
    dsh1 = (req("/api/dsh/current/goal").get("goal") or {})
    out["steps"] = steps
    out["after"] = {"app_phase": app1.get("phase"),
                    "dsh_phase": dsh1.get("phase"),
                    "app_dsh_goal": app1.get("dsh_goal") or {},
                    "binding": app1.get("binding_status")}
    out["sync_ok"] = (str(app1.get("phase") or "") == str(dsh1.get("phase") or "")
                      and str((app1.get("binding_status") or {}).get("status")) != "drift")
    out["ok"] = bool(
        out["before"]["app_phase"] == "active"
        and steps and all(x["ok"] for x in steps)
        and "pause" in steps[1]["text"].lower()
        and "resume" in steps[2]["text"].lower()
        and out["after"]["dsh_phase"] == "active"
        and out["sync_ok"])
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
