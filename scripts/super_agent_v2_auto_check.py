# -*- coding: utf-8 -*-
"""验证工作区任务在 auto 模式下自动路由到 V2 主链。"""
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
    if data is None:
        r = urllib.request.Request(url, method="GET")
    else:
        r = urllib.request.Request(
            url, data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(r, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def main():
    out = {"ok": False}
    run = (req("/api/super_agent/unified/run", {
        "task": "列出当前项目目录的文件并统计数量", "mode": "auto"}) or {}).get("run") or {}
    rid = str(run.get("id") or "")
    latest = {}
    end = time.time() + 150
    while time.time() < end:
        time.sleep(2)
        latest = (req("/api/super_agent/unified/status") or {}).get("latest") or {}
        if str(latest.get("id") or "") == rid and str(latest.get("status") or "") not in (
                "running", "queued"):
            break
    out["run"] = {"id": rid, "kind": run.get("kind"),
                  "mode": run.get("mode"),
                  "route_reason": run.get("route_reason"),
                  "status": latest.get("status"),
                  "final": str(latest.get("final") or "")[:300],
                  "lanes": latest.get("activation"),
                  "elapsed_s": latest.get("elapsed_s")}
    out["ok"] = bool(run.get("kind") == "v2"
                     and run.get("mode") == "v2"
                     and latest.get("status") == "done"
                     and len(str(latest.get("final") or "")) >= 10)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
