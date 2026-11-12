# -*- coding: utf-8 -*-
"""DSH 执行队列 worker：等待 DSH 空闲，把任务提交当前会话执行。"""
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
            try:
                st = dc._get("/api/dsh/current/status", timeout=10)
            except Exception:
                st = {}
            if not st.get("running"):
                req = rows[0]
                _log("claim " + str(req.get("id")))
                try:
                    ev = run(str(req.get("task") or ""), execute_dsh=False)
                    ans = dc.submit(str(req.get("task") or ""), timeout=180)
                    sid = str(ans.get("session_id") or "")
                    ev = record_dsh_execution(
                        str(req.get("task") or ""), "dsh_client.submit",
                        str(ans.get("answer") or ""), 0, session_id=sid)
                    out = {"ok": True, "request": req, "run_id": ev.get("run_id"),
                           "answer": ans.get("answer"), "dsh": ev.get("dsh"),
                           "checked_at": time.time()}
                    # 标记完成
                    allrows = json.loads(DSH_QUEUE.read_text(encoding="utf-8"))
                    for x in allrows:
                        if x.get("id") == req.get("id"):
                            x["status"] = "done"
                    DSH_QUEUE.write_text(json.dumps(allrows, ensure_ascii=False,
                                                    indent=1), encoding="utf-8")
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
