# -*- coding: utf-8 -*-
"""统一 Super Agent 失败/取消任务重试验收。"""
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _token():
    try:
        return (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        return ""
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def req(path, data=None, timeout=90):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + _token()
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
        "task": "请只回复：重试验收通过", "mode": "local"}) or {}).get("run") or {}
    old_id = str(run.get("id") or "")
    time.sleep(1)
    req("/api/super_agent/unified/cancel", {"run_id": old_id})
    end0 = time.time() + 20
    while time.time() < end0:
        st0 = req("/api/super_agent/unified/status").get("latest") or {}
        if (str(st0.get("id") or "") == old_id
                and str(st0.get("status") or "") == "canceled"):
            break
        time.sleep(1)
    time.sleep(1)
    rr = req("/api/super_agent/unified/retry", {})
    new_run = (rr.get("run") or {})
    new_id = str(new_run.get("id") or "")
    final = {}
    end = time.time() + 240
    while time.time() < end:
        # 按 run_id 精确读取：并发 watchdog 会把 latest 覆盖成旧的 canceled 记录。
        st = (req("/api/super_agent/unified/status?run_id=" + new_id)
              .get("latest") or {})
        if str(st.get("id") or "") == new_id:
            final = st
            if str(st.get("status") or "") not in ("running", "queued"):
                break
        time.sleep(3)
    out = {"ok": bool(rr.get("ok") and new_id and new_id != old_id
                      and final.get("status") == "done"),
           "old_id": old_id,
           "new_id": new_id,
           "retry_of": new_run.get("retry_of") or rr.get("retry_of"),
           "final_status": final.get("status"),
           "final": str(final.get("final") or "")[:160]}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
