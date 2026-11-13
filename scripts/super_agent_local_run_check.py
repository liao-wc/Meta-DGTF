#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Real local DSH execution acceptance through unified Super Agent."""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()


def req(path, method="GET", data=None, timeout=90):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(request, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        t0 = time.time()
        run = req("/api/super_agent/unified/run", method="POST",
                  data={"task": "请读取 README.md 并用一句话总结项目用途",
                        "mode": "local", "force": True})
        r = run.get("run") or {}
        rid = str(r.get("id") or "")
        wdir = str(r.get("worker_dir") or "")
        check("run.submitted", run.get("ok") and bool(rid),
              {"id": rid, "kind": r.get("kind"), "worker_dir": wdir})

        latest = r
        for _ in range(40):
            time.sleep(3)
            st = req("/api/super_agent/unified/status").get("latest") or {}
            if str(st.get("id") or "") != rid:
                continue
            latest = st
            if str(st.get("status") or "") not in ("running", "queued"):
                break
        elapsed = round(time.time() - t0, 1)
        check("run.done", str(latest.get("status") or "") == "done"
              and bool(latest.get("final")),
              {"status": latest.get("status"), "elapsed_s": elapsed,
               "kind": latest.get("kind"),
               "final": str(latest.get("final") or "")[:300]})
        check("run.local_worker", str(latest.get("kind") or "") == "local"
              and bool(wdir), {"kind": latest.get("kind"),
                               "worker_dir": wdir})
        result_file = (ROOT / wdir / "result.json") if wdir else None
        check("run.workspace_result", bool(result_file and result_file.is_file()),
              {"path": str(result_file) if result_file else ""})

        row = None
        for _ in range(12):
            ob = req("/api/super_agent/outbox?limit=50")
            row = next((x for x in (ob.get("outbox") or [])
                        if str(x.get("ticket_id") or "") == rid), None)
            if row is not None and row.get("status") == "sent":
                break
            time.sleep(1)
        check("run.outbox_sent", bool(row) and row.get("status") == "sent",
              {k: (row or {}).get(k) for k in (
                  "status", "attempts", "delivery_result")})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
