# -*- coding: utf-8 -*-
"""验证 active 但 disarmed 的目标能被 /goal resume 重新激活。"""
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


def cmd(sid, line):
    r = req("/api/dsh/commands/execute", {"session_id": sid, "line": line})
    return str(((r.get("command") or {}).get("result") or {}).get("text") or "")


def activation(text):
    for ln in str(text or "").splitlines():
        if ln.strip().startswith("Activation:"):
            return ln.split(":", 1)[1].strip()
    return ""


def main():
    out = {"ok": False}
    main_state = (req("/api/dsh/app_state").get("state") or {})
    main_sid = str(main_state.get("main_session_id") or "")
    sess = (req("/api/dsh/sessions/new", {}) or {}).get("session_id") or ""
    out["test_session"] = sess
    try:
        created = cmd(sess, "/goal 目标重新激活测试")
        out["created"] = {"phase": "active" if "Status: active" in created else "?",
                          "activation": activation(created)}
        # A normal user message disarms an active goal in DSH.
        req("/api/dsh/sessions/prompt", {
            "session_id": sess, "task": "请只回复：ok", "mode": "queue"})
        time.sleep(1.0)
        try:
            req("/api/dsh/sessions/" + sess + "/cancel", {})
        except Exception:
            pass
        before = cmd(sess, "/goal")
        out["after_message"] = {"activation": activation(before),
                                "phase": "active" if "Status: active" in before else "?"}
        resumed = cmd(sess, "/goal resume")
        out["resume"] = {"activation": activation(resumed),
                         "text": resumed[:160]}
        after = cmd(sess, "/goal")
        out["after_resume"] = {"activation": activation(after)}
        out["ok"] = bool(
            out["created"]["activation"] == "armed"
            and out["after_resume"]["activation"] == "armed")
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
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
