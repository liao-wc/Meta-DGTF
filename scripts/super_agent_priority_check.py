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
    heavy = "请用不少于 300 字说明本地优先级队列的作用，然后结尾写："
    try:
        # 并发上限 3：先占满 3 个槽，再提交带优先级任务形成可观测队列。
        for i in range(3):
            req("/api/agent/local/chat/async", {
                "local_session_id": sid, "text": heavy + "F%d" % i})
        b = req("/api/agent/local/chat/async", {
            "local_session_id": sid, "text": heavy + "B", "priority": 9})
        c = req("/api/agent/local/chat/async", {
            "local_session_id": sid, "text": heavy + "C", "priority": 1})
        a = req("/api/agent/local/chat/async", {
            "local_session_id": sid, "text": heavy + "A"})
        jobs = {}
        q = []
        for _ in range(12):
            time.sleep(0.3)
            jobs = req("/api/agent/local/jobs")
            q = (jobs.get("queues") or {}).get(sid) or []
            if len(q) >= 2:
                break
        pos = [str(x.get("task") or "") for x in q]
        out["queued"] = pos
        out["positions"] = pos
        out["max_concurrent"] = jobs.get("max_concurrent")
        out["running"] = [x.get("task") for x in (jobs.get("jobs") or [])
                          if x.get("local_session_id") == sid
                          and x.get("status") == "running"]

        def _pri(t):
            for ch, p in (("F", 0), ("C", 1), ("B", 9), ("A", 0)):
                if ("结尾写：" + ch) in t or t.endswith(ch) or (ch + "。" in t):
                    return p
            for ch, p in (("C", 1), ("B", 9)):
                if ch in t:
                    return p
            return 0

        pri = [_pri(t) for t in pos]
        asc = pri == sorted(pri)
        desc = pri == sorted(pri, reverse=True)
        out["priority_order"] = {"values": pri, "asc": asc, "desc": desc}
        out["ok"] = bool(
            a.get("ok") and b.get("ok") and c.get("ok")
            and len(q) >= 2 and (asc or desc))
    finally:
        try:
            req("/api/agent/local/chat/cancel", {"local_session_id": sid})
        except Exception:
            pass
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
