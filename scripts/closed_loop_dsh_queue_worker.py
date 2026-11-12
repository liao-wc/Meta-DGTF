# -*- coding: utf-8 -*-
"""DSH 执行队列 worker：把任务直接提交当前 DSH 会话执行。"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "closed_loop_dsh_queue_result.json"
LOG = ROOT / "docs" / "closed_loop_dsh_queue.log"


def _log(msg):
    with LOG.open("a", encoding="utf-8") as f:
        f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))


def _submit_fast(task, timeout=180, poll=1.0):
    """提交当前会话并尽快捕获本次 assistant 回复，不依赖整个会话 idle。"""
    from dgtf_super_agent.src import dsh_client as dc
    before = 0
    try:
        before = int(dc._get("/api/dsh/current/messages?limit=1").get("as_of") or 0)
    except Exception:
        before = 0
    started = dc._post("/api/dsh/direct", {"task": str(task or "")[:8000],
                                           "mode": "queue"}, timeout=30)
    if not started.get("ok"):
        raise RuntimeError(str(started.get("error") or "dsh_submit_failed"))
    deadline = time.time() + max(20.0, float(timeout or 180))
    while time.time() < deadline:
        try:
            now = dc._get("/api/dsh/current/messages?limit=200", timeout=30)
        except Exception:
            time.sleep(poll)
            continue
        answer = ""
        for m in (now.get("messages") or []):
            try:
                if int(m.get("seq") or 0) <= before:
                    continue
            except Exception:
                continue
            if str(m.get("role") or "") == "assistant":
                txt = str(m.get("text") or "").strip()
                if txt:
                    answer = txt
        if answer:
            return {"ok": True, "answer": answer,
                    "session_id": (dc.session_info().get("active") or {}).get("session_id"),
                    "mode": "current-session-fast"}
        time.sleep(max(0.5, float(poll or 1.0)))
    raise RuntimeError("dsh_fast_timeout")


def main():
    from dgtf_super_agent.src.closed_loop import (
        pending_dsh_executions, run, record_dsh_execution, DSH_QUEUE)
    from dgtf_super_agent.src import dsh_client as dc
    _log("worker start")
    deadline = time.time() + 1800
    while time.time() < deadline:
        try:
            rows = pending_dsh_executions()
        except Exception:
            rows = []
        if rows:
            req = rows[0]
            _log("submit " + str(req.get("id")))
            try:
                ev = run(str(req.get("task") or ""), execute_dsh=False)
                ans = _submit_fast(str(req.get("task") or ""), timeout=180)
                sid = str(ans.get("session_id") or "")
                ev = record_dsh_execution(
                    str(req.get("task") or ""), "dsh_client.submit",
                    str(ans.get("answer") or ""), 0, session_id=sid)
                out = {"ok": True, "request": req, "run_id": ev.get("run_id"),
                       "answer": ans.get("answer"), "dsh": ev.get("dsh"),
                       "checked_at": time.time()}
                allrows = json.loads(DSH_QUEUE.read_text(encoding="utf-8"))
                for x in allrows:
                    if x.get("id") == req.get("id"):
                        x["status"] = "done"
                DSH_QUEUE.write_text(
                    json.dumps(allrows, ensure_ascii=False, indent=1),
                    encoding="utf-8")
                OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                               encoding="utf-8")
                _log("done " + str(req.get("id")))
                return 0
            except Exception as exc:  # noqa: BLE001
                _log("failed: %s" % exc)
                out = {"ok": False, "request": req,
                       "error": "%s: %s" % (type(exc).__name__, exc),
                       "checked_at": time.time()}
                OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                               encoding="utf-8")
                return 1
        time.sleep(2)
    _log("timeout")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
