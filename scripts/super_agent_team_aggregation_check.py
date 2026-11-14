#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Online team aggregation check with intentionally different child answers."""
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
    last = None
    for _ in range(20):
        try:
            token = (ROOT / "dgtf_memory" / ".access_token").read_text(
                encoding="utf-8").strip()
            url = BASE + path + ("&" if "?" in path else "?") + "t=" + token
            body = None
            headers = {}
            if data is not None:
                body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                headers["Content-Type"] = "application/json"
            request = urllib.request.Request(url, data=body, headers=headers,
                                             method=method)
            with urllib.request.urlopen(request, context=CTX,
                                        timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(3)
    raise last


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        task = ("请分别从架构、测试、发布三个角度回答，每个角度各给一句"
                "不同结论，然后统一输出。不要只说一个角度。")
        run = req("/api/super_agent/unified/run", method="POST",
                  data={"task": task, "mode": "team", "force": True})
        r = run.get("run") or {}
        rid = str(r.get("id") or "")
        qid = str(r.get("queue_id") or "")
        check("team_agg.ticket", bool(rid) and bool(qid),
              {"id": rid, "queue_id": qid, "kind": r.get("kind")})

        row = {}
        for _ in range(400):
            time.sleep(3)
            q = req("/api/agent/closed_loop/queue", timeout=60)
            row = next((x for x in (q.get("rows") or [])
                        if str(x.get("id") or "") == qid), {})
            if str(row.get("status") or "") in ("done", "failed"):
                break
        answer = str(row.get("answer") or "")
        check("team_agg.done", str(row.get("status") or "") == "done",
              {"status": row.get("status"), "error": row.get("error"),
               "children_done": row.get("children_done"),
               "elapsed_s": row.get("elapsed_s")})

        gov = {}
        sources = []
        try:
            latest = json.loads((ROOT / "docs" / "closed_loop_dsh_queue_result.json")
                                 .read_text(encoding="utf-8"))
            if str(latest.get("request", {}).get("id") or "") == qid:
                unified = latest.get("unified") or {}
                gov = unified.get("governance") or {}
                sources = unified.get("sources") or []
        except Exception:
            pass
        aggregation = str(gov.get("aggregation") or "")
        llm_source = str(gov.get("llm_source") or "")
        multi = (aggregation == "multi_result"
                 or llm_source == "super_agent_key"
                 or len(sources) >= 2)
        check("team_agg.aggregated",
              bool(answer) and multi
              and ("综合结论" in answer or "Super Agent 统一输出" in answer),
              {"aggregation": aggregation, "llm_source": llm_source,
               "source_count": len(sources),
               "answer_head": answer[:800],
               "governance": gov})
        angles = {k: (k in answer) for k in ("架构", "测试", "发布")}
        check("team_agg.angle_coverage", sum(1 for v in angles.values() if v) >= 2,
              angles)
        check("team_agg.real_children",
              int(row.get("children_done") or 0) >= 2
              and not row.get("fallback"),
              {"children_done": row.get("children_done"),
               "fallback": row.get("fallback")})
        check("team_agg.sources", len(sources) >= 2,
              {"source_count": len(sources)})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
