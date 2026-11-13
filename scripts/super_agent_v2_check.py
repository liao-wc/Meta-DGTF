#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Real V2 main-chain execution with the Super-Agent key."""
import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

try:
    # 直接运行（未经过验收 runner 的 UTF-8 环境）时，避免 GBK 控制台编码崩溃
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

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
        status = req("/api/agent/v2main/llm_status")
        check("v2.llm_status", status.get("ok") is True
              and status.get("configured") is True
              and status.get("credential_policy") == "super_agent_key_only",
              {"configured": status.get("configured"),
               "api_key_env": status.get("api_key_env"),
               "policy": status.get("credential_policy"),
               "base_url": status.get("base_url"),
               "model": status.get("model")})

        task = "请分析这个项目的核心目标，并用一句话总结，同时给出主要依据。"
        run = req("/api/super_agent/unified/run", method="POST",
                  data={"task": task, "mode": "v2", "force": True})
        r = run.get("run") or {}
        rid = str(r.get("id") or "")
        check("v2.ticket", bool(rid) and str(r.get("kind") or "") == "v2",
              {"id": rid, "kind": r.get("kind"),
               "route_decision": r.get("route_decision")})

        latest = r
        for _ in range(120):
            time.sleep(3)
            st = req("/api/super_agent/unified/status?run_id=" + rid).get("latest") or {}
            if str(st.get("id") or "") != rid:
                continue
            latest = st
            if str(st.get("status") or "") not in ("running", "queued"):
                break
        _final = str(latest.get("final") or "")
        check("v2.done", str(latest.get("status") or "") == "done"
              and bool(_final.strip()),
              {"status": latest.get("status"),
               "final": _final[:500]})
        check("v2.grounded", any(k in _final for k in (
            "DGTF", "Meta-DGTF", "README", "推理", "工作台")),
              {"grounded": any(k in _final for k in (
                  "DGTF", "Meta-DGTF", "README", "推理", "工作台")),
               "final_head": _final[:240]})
        v2 = latest.get("v2") or {}
        lanes = [x.get("lane") if isinstance(x, dict) else str(x)
                 for x in (v2.get("lanes") or [])]
        check("v2.snapshot", isinstance(v2, dict) and bool(v2)
              and str(v2.get("status") or "") == "done",
              {"status": v2.get("status"),
               "lanes": lanes,
               "llm_source": v2.get("llm_source"),
               "answer_chars": len(str(v2.get("answer") or "")),
               "cost": v2.get("cost")})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
