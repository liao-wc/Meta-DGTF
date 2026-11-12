# -*- coding: utf-8 -*-
"""等待当前 DSH 回合结束后，在后台执行一次四者闭环 DSH 实机验收。"""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "closed_loop_dsh_acceptance.json"
LOG = ROOT / "docs" / "closed_loop_dsh_acceptance.log"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(
    encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()


def _log(msg):
    with LOG.open("a", encoding="utf-8") as f:
        f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))


def _get(path):
    with urllib.request.urlopen(BASE + path + ("&" if "?" in path else "?")
                                + "t=" + TOKEN, context=CTX, timeout=30) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _post(path, payload, timeout=300):
    req = urllib.request.Request(
        BASE + path + "?t=" + TOKEN,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def main():
    _log("start wait for DSH idle")
    deadline = time.time() + 1800
    while time.time() < deadline:
        try:
            st = _get("/api/dsh/current/status")
            if not st.get("running"):
                _log("dsh idle")
                break
        except Exception as exc:
            _log("status error: %s" % exc)
        time.sleep(3)
    else:
        out = {"ok": False, "error": "dsh_busy_timeout"}
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        _log("timeout waiting dsh")
        return 1
    try:
        r = _post("/api/agent/closed_loop/run", {
            "task": "请执行只读检查并只回复：可以。",
            "execute_dsh": True,
        }, timeout=300)
        ev = (r or {}).get("evidence") or {}
        out = {"ok": bool((ev.get("dsh") or {}).get("executed")),
               "http_ok": bool((r or {}).get("ok")),
               "run_id": ev.get("run_id"),
               "dsh": ev.get("dsh"),
               "final_answer": ev.get("final_answer"),
               "evidence": ev,
               "checked_at": time.time()}
    except Exception as exc:  # noqa: BLE001
        out = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc),
               "checked_at": time.time()}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    _log("finished ok=%s" % out.get("ok"))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
