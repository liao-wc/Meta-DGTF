# -*- coding: utf-8 -*-
"""统一 Super Agent 失败/取消任务重试验收。"""
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def req(path, data=None, timeout=90):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    r = urllib.request.Request(
        url, data=None if data is None else json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
        method="GET" if data is None else "POST")
    with urllib.request.urlopen(r, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def main():
    out = {"ok": False}
    run = (req("/api/super_agent/unified/run", {
        "task": "请只回复：重试验收通过", "mode": "local"}) or {}).get("run") or {}
    old_id = str(run.get("id") or "")
    time.sleep(1)
    req("/api/super_agent/unified/cancel", {"run_id": old_id})
    time.sleep(1)
    rr = req("/api/super_agent/unified/retry", {})
    new_run = (rr.get("run") or {})
    new_id = str(new_run.get("id") or "")
    final = {}
    end = time.time() + 60
    while time.time() < end:
        st = req("/api/super_agent/unified/status").get("latest") or {}
        if str(st.get("id") or "") == new_id:
            final = st
            if str(st.get("status") or "") not in ("running", "queued"):
                break
        time.sleep(1)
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
