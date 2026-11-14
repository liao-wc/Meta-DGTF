#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Acceptance: Super Agent conversation messages must not queue by default."""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(
    encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def req(path, method="GET", data=None, timeout=60):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers,
                                     method=method)
    with urllib.request.urlopen(request, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        sid = "local-nq-check-" + str(int(time.time() * 1000))
        rows = []
        for text in ("请只回复：A", "请只回复：B"):
            rows.append(req("/api/agent/local/chat/async", method="POST",
                            data={"local_session_id": sid, "text": text}))
            time.sleep(0.3)
        check("no_queue.accepted", all(r.get("ok") for r in rows), rows)
        check("no_queue.not_queued",
              all(not r.get("queued") and not r.get("position")
                  for r in rows),
              [{"queued": r.get("queued"),
                "position": r.get("position")} for r in rows])
        keys = [str(r.get("job_key") or "") for r in rows]
        check("no_queue.independent_jobs",
              len(keys) == 2 and all(keys) and keys[0] != keys[1], keys)
        deadline = time.time() + 300
        status = {}
        while time.time() < deadline:
            time.sleep(3)
            status = req("/api/agent/local/chat/status?local_session_id=" + sid,
                         timeout=60)
            if status.get("pending") is False:
                break
        check("no_queue.finished", status.get("pending") is False,
              {"pending": status.get("pending"),
               "status": status.get("status"),
               "task": (status.get("entry") or {}).get("task")})
        # 同一 local session 的两条消息必须都结束，避免下一条验收被残留槽拖住。
        settled = False
        deadline2 = time.time() + 180
        while time.time() < deadline2:
            jobs = req("/api/agent/local/jobs").get("jobs") or []
            mine = [j for j in jobs
                    if str(j.get("local_session_id") or "") == sid
                    and str(j.get("status") or "") in ("running", "queued")]
            if not mine:
                settled = True
                break
            time.sleep(3)
        check("no_queue.all_jobs_settled", settled, {"session_id": sid})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
