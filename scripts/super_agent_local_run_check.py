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
        _timings = {}
        # local_run 验收不需要 worktree 隔离；worktree 套件会全局打开它，
        # 若不关闭会因隔离准备耗时被误判为提交失败。
        try:
            req("/api/super_agent/worker_isolation", method="POST",
                data={"enabled": False, "mode": "worktree",
                      "merge_mode": "patch", "cleanup": True})
        except Exception:
            pass
        # 先等本地队列清空，避免排在前面的测试任务把本套件的首个任务拖慢。
        try:
            for _ in range(60):
                _jobs = req("/api/agent/local/jobs").get("jobs") or []
                _queues = req("/api/agent/local/jobs").get("queues") or {}
                _active = len(_jobs) + sum(len(v or []) for v in _queues.values())
                if _active == 0:
                    break
                time.sleep(1)
        except Exception:
            pass
        _run_sid = "local-run-check-" + str(int(time.time() * 1000))
        run = req("/api/super_agent/unified/run", method="POST",
                  data={"task": "请只读检查并只回复：本地验收通过",
                        "mode": "local", "force": True,
                        "local_session_id": _run_sid})
        r = run.get("run") or {}
        rid = str(r.get("id") or "")
        wdir = str(r.get("worker_dir") or "")
        check("run.submitted", run.get("ok") and bool(rid),
              {"id": rid, "kind": r.get("kind"), "worker_dir": wdir})

        latest = r
        for _ in range(420):
            time.sleep(1)
            st = req("/api/super_agent/unified/status?run_id=" + rid).get("latest") or {}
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

        _timings["first_run"] = round(time.time() - t0, 1)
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

        _timings["outbox"] = round(time.time() - t0, 1)
        # 第二个本地任务：验证 latest 与历史条目按 ticket 隔离，不互相覆盖。
        run2 = req("/api/super_agent/unified/run", method="POST",
                   data={"task": "请执行命令：Write-Output 'multi-task-ok'，并返回输出。",
                         "mode": "local", "force": True,
                         "local_session_id": _run_sid})
        r2 = run2.get("run") or {}
        rid2 = str(r2.get("id") or "")
        latest2 = r2
        for _ in range(420):
            time.sleep(1)
            st2 = req("/api/super_agent/unified/status?run_id=" + rid2).get("latest") or {}
            if str(st2.get("id") or "") != rid2:
                continue
            latest2 = st2
            if str(st2.get("status") or "") not in ("running", "queued"):
                break
        check("multi_task.second_done",
              str(latest2.get("status") or "") == "done"
              and "multi-task-ok" in str(latest2.get("final") or ""),
              {"id": rid2, "status": latest2.get("status"),
               "final": str(latest2.get("final") or "")[:240]})
        _timings["second_run"] = round(time.time() - t0, 1)
        selected = req("/api/super_agent/unified/status?run_id=" + rid2).get("latest") or {}
        check("multi_task.run_status_isolated",
              str(selected.get("id") or "") == rid2,
              {"selected": selected.get("id"), "expected": rid2})
        tickets = req("/api/super_agent/tickets?limit=30").get("tickets") or []
        t1 = next((x for x in tickets if x.get("ticket_id") == rid), None)
        t2 = next((x for x in tickets if x.get("ticket_id") == rid2), None)
        # ticket store 可能晚于 unified 状态落盘；轮询到两个 ticket 都收口。
        for _ in range(60):
            if (t1 and t2
                    and str(t1.get("status") or "") == "done"
                    and str(t2.get("status") or "") == "done"):
                break
            time.sleep(2)
            tickets = req("/api/super_agent/tickets?limit=30").get("tickets") or []
            t1 = next((x for x in tickets if x.get("ticket_id") == rid), None)
            t2 = next((x for x in tickets if x.get("ticket_id") == rid2), None)
        check("multi_task.ticket_isolation",
              bool(t1) and bool(t2)
              and str(t1.get("status") or "") == "done"
              and str(t2.get("status") or "") == "done",
              {"first": {k: (t1 or {}).get(k) for k in ("status", "stage")},
               "second": {k: (t2 or {}).get(k) for k in ("status", "stage")}})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    out["timings"] = {**locals().get("_timings", {}),
                       "total": round(time.time() - locals().get("t0", time.time()), 1)}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
