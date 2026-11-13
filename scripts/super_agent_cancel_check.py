# -*- coding: utf-8 -*-
"""统一 Super Agent 取消当前任务验收。"""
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
    r = urllib.request.Request(
        url, data=None if data is None else json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
        method="GET" if data is None else "POST")
    with urllib.request.urlopen(r, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _drain():
    for _ in range(15):
        jobs = (req("/api/agent/local/jobs") or {}).get("jobs") or []
        if not jobs:
            return
        for j in jobs:
            sid = str(j.get("local_session_id") or "")
            if sid:
                try:
                    req("/api/agent/local/chat/cancel",
                        {"local_session_id": sid})
                except Exception:
                    pass
        time.sleep(1)


def main():
    out = {"ok": False}
    _drain()
    run = (req("/api/super_agent/unified/run", {
        "task": "请读取 README 并等待取消验收", "mode": "local"}) or {}).get("run") or {}
    rid = str(run.get("id") or "")
    time.sleep(2)
    c1 = req("/api/super_agent/unified/cancel", {"run_id": rid})
    final = {}
    end = time.time() + 30
    while time.time() < end:
        st = req("/api/super_agent/unified/status").get("latest") or {}
        if str(st.get("id") or "") == rid:
            final = st
            if str(st.get("status") or "") == "canceled":
                break
        time.sleep(1)
    c2 = req("/api/super_agent/unified/cancel", {"run_id": rid})
    out = {"ok": bool(c1.get("ok")
                      and final.get("status") == "canceled"
                      and not c2.get("ok")),
           "run_id": rid,
           "cancel1": {"ok": c1.get("ok"), "detail": c1.get("detail")},
           "final_status": final.get("status"),
           "final": str(final.get("final") or "")[:160],
           "cancel2": {"ok": c2.get("ok"), "error": c2.get("error")}}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
