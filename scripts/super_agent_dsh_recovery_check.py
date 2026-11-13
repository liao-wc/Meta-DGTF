#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DSH crash/restart recovery acceptance."""
import json
import ssl
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BASE = "https://127.0.0.1:8765"
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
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
        from dgtf_app import dsh_recovery as dr
        text = ("任务已停止DSH 进程在本轮完成前退出，重新启动后本轮已中止。"
                "未完成的工具调用结果未知。")
        check("recovery.marker", dr.is_dsh_disconnect_error(text) is True,
              text)
        with tempfile.TemporaryDirectory() as td:
            up = Path(td) / "unified.json"
            up.write_text(json.dumps({
                "latest": {"id": "sa-x", "status": "running", "final": ""},
                "runs": [{"id": "sa-y", "status": "queued", "final": ""}],
            }, ensure_ascii=False), encoding="utf-8")
            a = dr.recover_unified_control("test", path=up)
            d = json.loads(up.read_text(encoding="utf-8"))
            check("recovery.unified",
                  a.get("recovered") == 2
                  and d["latest"]["status"] == "interrupted"
                  and "结果未知" in d["latest"]["final"],
                  a)
            qp = Path(td) / "queue.json"
            qp.write_text(json.dumps({"rows": [
                {"id": "q1", "status": "submitting"},
                {"id": "q2", "status": "done"},
                {"id": "q3", "status": "submitting",
                 "started_at": __import__("time").time(),
                 "heartbeat_at": __import__("time").time()},
            ]}, ensure_ascii=False), encoding="utf-8")
            b = dr.recover_team_queue("test", path=qp)
            q = json.loads(qp.read_text(encoding="utf-8"))
            check("recovery.team",
                  b.get("recovered") == 2 and b.get("requeued") == 1
                  and b.get("failed") == 1
                  and q["rows"][0]["status"] == "failed"
                  and q["rows"][1]["status"] == "done"
                  and q["rows"][2]["status"] == "pending", b)
            qp2 = Path(td) / "queue_degraded.json"
            qp2.write_text(json.dumps({"rows": [
                {"id": "d1", "status": "done", "degraded_dsh": True,
                 "dsh_retry_pending": True, "retry_count": 0},
            ]}, ensure_ascii=False), encoding="utf-8")
            rq = dr.requeue_degraded_team(path=qp2)
            q2 = json.loads(qp2.read_text(encoding="utf-8"))
            check("recovery.requeue",
                  rq.get("requeued") == 1
                  and q2["rows"][0]["status"] == "pending"
                  and q2["rows"][0]["retry_count"] == 1
                  and q2["rows"][0]["dsh_retry_pending"] is False, rq)
        st = req("/api/super_agent/dsh_recovery")
        check("recovery.endpoint_get", st.get("ok") is True, st)
        rr = req("/api/super_agent/dsh_recovery/recover", method="POST",
                 data={"reason": "integration_check"})
        check("recovery.endpoint_post", rr.get("ok") is True, rr)
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
