# -*- coding: utf-8 -*-
"""本地任务优先级队列验收。"""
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
    sid = "sa-priority-%d" % int(time.time())
    out = {"ok": False, "local_session_id": sid}
    try:
        a = req("/api/agent/local/chat/async", {
            "local_session_id": sid,
            "text": "请用不少于 300 字说明本地优先级队列的作用，然后结尾写：优先级队列A"})
        b = req("/api/agent/local/chat/async", {
            "local_session_id": sid, "text": "请只回复：优先级队列B",
            "priority": 9})
        c = req("/api/agent/local/chat/async", {
            "local_session_id": sid, "text": "请只回复：优先级队列C",
            "priority": 1})
        # 首个任务较重，轮询捕捉尚未出队的 B/C（0.3s 粒度，最多 3s）
        jobs = {}
        for _ in range(10):
            time.sleep(0.3)
            jobs = req("/api/agent/local/jobs")
            if (jobs.get("queues") or {}).get(sid):
                break
        q = (jobs.get("queues") or {}).get(sid) or []
        out["queued"] = q
        out["positions"] = [x.get("task") for x in q]
        out["running"] = [x.get("task") for x in (jobs.get("jobs") or [])
                          if x.get("local_session_id") == sid
                          and x.get("status") == "running"]
        out["ok"] = bool(
            a.get("ok") and b.get("ok") and c.get("ok")
            and len(q) >= 2
            and "C" in str(q[0].get("task") or "")
            and "B" in str(q[1].get("task") or ""))
    finally:
        try:
            req("/api/agent/local/chat/cancel", {"local_session_id": sid})
        except Exception:
            pass
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
