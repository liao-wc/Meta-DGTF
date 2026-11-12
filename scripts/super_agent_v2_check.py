# -*- coding: utf-8 -*-
"""验证统一 Super Agent 的 V2 主执行链模式。"""
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"


def req(path, data=None, timeout=60):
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
        "task": "请计算 1+1 并给出结果", "mode": "v2"}) or {}).get("run") or {}
    rid = str(run.get("id") or "")
    latest = {}
    end = time.time() + 120
    while time.time() < end:
        time.sleep(1)
        latest = (req("/api/super_agent/unified/status") or {}).get("latest") or {}
        if str(latest.get("id") or "") == rid and str(latest.get("status") or "") not in (
                "running", "queued"):
            break
    out["run"] = {"id": rid, "kind": run.get("kind"),
                  "status": latest.get("status"),
                  "final": latest.get("final"),
                  "lanes": latest.get("activation"),
                  "elapsed_s": latest.get("elapsed_s")}
    out["ok"] = bool(run.get("kind") == "v2"
                     and latest.get("status") == "done"
                     and "2" in str(latest.get("final") or "")
                     and "deterministic" in (latest.get("activation") or []))
    print(json.dumps(out, ensure_ascii=False, indent=1))
    raise SystemExit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
