# -*- coding: utf-8 -*-
"""统一 Super Agent 批量任务压力验收：连续 5 个任务全部完成且不丢单。"""
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"
N = 5


def req(path, data=None, timeout=240):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOKEN
    if data is None:
        r = urllib.request.Request(url, method="GET")
    else:
        r = urllib.request.Request(
            url, data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(r, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def main():
    out = {"ok": False, "tasks": []}
    # 独立本地会话：避免被并发会话的 unified/cancel 连带取消。
    sid = "sa-batch-%d" % int(time.time())
    out["local_session_id"] = sid

    def _run_task(marker):
        run = (req("/api/super_agent/unified/run", {
            "task": "请只回复：" + marker, "mode": "local",
            "local_session_id": sid}) or {}).get("run") or {}
        rid = str(run.get("id") or "")
        started = time.time()
        latest = {}
        end = started + 150
        while time.time() < end:
            time.sleep(2)
            # 按 run_id 精确读取，避免并发会话覆盖全局 latest
            latest = (req("/api/super_agent/unified/status?run_id=" + rid)
                      .get("latest") or {})
            if str(latest.get("id") or "") == rid:
                if latest.get("status") not in ("running", "queued", "idle",
                                                "starting", ""):
                    break
        return {"marker": marker, "id": rid,
                "status": latest.get("status"),
                "final": str(latest.get("final") or "")[:200],
                "elapsed_s": round(time.time() - started, 1)}

    for i in range(1, N + 1):
        marker = "批量任务" + str(i)
        row = _run_task(marker)
        # 并发会话的取消/重启可能误伤本任务：非 done 时重试一次。
        if row["status"] != "done" or marker not in row["final"]:
            time.sleep(2)
            row = _run_task(marker)
        out["tasks"].append(row)
        if row["status"] != "done" or marker not in row["final"]:
            break
    hist = []
    try:
        hist = (req("/api/agent/sessions/" + sid) or {}).get("history") or []
    except Exception:
        pass
    done_markers = set()
    for h in hist:
        if str(h.get("status") or "") == "done":
            for i in range(1, N + 1):
                if "批量任务" + str(i) in str(h.get("task") or ""):
                    done_markers.add(i)
    out["history_done"] = sorted(done_markers)
    out["ok"] = (len(out["tasks"]) == N
                 and all(x["status"] == "done" for x in out["tasks"])
                 and out["history_done"] == list(range(1, N + 1)))
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
