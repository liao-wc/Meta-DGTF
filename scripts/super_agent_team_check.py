#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Team parallel dispatch acceptance through the App supervisor."""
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


def req(path, method="GET", data=None, timeout=120):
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
        probe_name = "team_full_access_probe_%d.txt" % int(time.time())
        probe = ROOT / probe_name
        task = ("请并行处理：在当前工作区创建文件 " + probe_name
                + "，内容为 team-full-access-ok；确认写入成功后回答："
                + "团队生产验收通过。不要只检查，必须实际写入。")
        run = req("/api/super_agent/unified/run", method="POST",
                  data={"task": task, "mode": "team", "force": True})
        r = run.get("run") or {}
        rid = str(r.get("id") or "")
        qid = str(r.get("queue_id") or "")
        check("team.ticket", bool(rid) and bool(qid)
              and str(r.get("kind") or "") == "team",
              {"id": rid, "queue_id": qid, "kind": r.get("kind"),
               "status": r.get("status")})

        row = {}
        for _ in range(130):
            time.sleep(3)
            q = req("/api/agent/closed_loop/queue")
            row = next((x for x in (q.get("rows") or [])
                        if str(x.get("id") or "") == qid), {})
            if str(row.get("status") or "") in ("done", "failed"):
                break
        answer = str(row.get("answer") or "")
        check("team.done", str(row.get("status") or "") == "done",
              {"status": row.get("status"), "error": row.get("error"),
               "children_done": row.get("children_done"),
               "elapsed_s": row.get("elapsed_s")})
        check("team.output", bool(answer)
              and ("团队生产验收通过" in answer),
              {"answer": answer[:500],
               "children_done": row.get("children_done")})
        wrote = False
        try:
            scored = probe.read_text(encoding="utf-8", errors="replace")
            wrote = "team-full-access-ok" in scored
        except Exception:
            wrote = False
        check("team.real_children",
              int(row.get("children_done") or 0) >= 2
              and not row.get("fallback"), {
                  "children_done": row.get("children_done"),
                  "fallback": row.get("fallback")})
        check("team.full_access_write", wrote, {"probe": str(probe)})
        try:
            if probe.is_file():
                probe.unlink()
        except Exception:
            pass
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
