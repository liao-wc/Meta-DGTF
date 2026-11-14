#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unified Super Agent router acceptance."""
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
        cfg = req("/api/super_agent/route/config")
        check("router.config", cfg.get("ok") is True
              and bool((cfg.get("config") or {}).get("model")),
              {"model": (cfg.get("config") or {}).get("model"),
               "llm_enabled": (cfg.get("config") or {}).get("llm_enabled"),
               "api_key_available": cfg.get("api_key_available"),
               "api_key_env": cfg.get("api_key_env")})

        answer = req("/api/super_agent/route/preview", method="POST",
                     data={"task": "你好"})
        check("router.answer", answer.get("executor") == "answer"
              and answer.get("source") == "deterministic",
              {"executor": answer.get("executor"),
               "source": answer.get("source"),
               "quick_answer": answer.get("quick_answer")})

        action = req("/api/super_agent/route/preview", method="POST",
                     data={"task": "打开工作台"})
        check("router.app_action", action.get("executor") == "app_action"
              and (action.get("action") or {}).get("target") == "view-chat",
              {"executor": action.get("executor"),
               "action": action.get("action")})

        local = req("/api/super_agent/route/preview", method="POST",
                    data={"task": "请读取 README.md 并总结", "mode": "local"})
        check("router.explicit_local", local.get("executor") == "local"
              and local.get("source") == "explicit",
              {"executor": local.get("executor"),
               "source": local.get("source")})

        team = req("/api/super_agent/route/preview", method="POST",
                   data={"task": "并行调研三个方向", "mode": "team"})
        check("router.explicit_team", team.get("executor") == "team",
              {"executor": team.get("executor"),
               "source": team.get("source")})

        run = req("/api/super_agent/unified/run", method="POST",
                  data={"task": "你好", "force": True, "async": True})
        rid = str((run.get("run") or {}).get("id") or "")
        done = {}
        for _ in range(60):
            time.sleep(2)
            st = req("/api/super_agent/unified/status?run_id=" + rid)
            done = st.get("latest") or {}
            if str(done.get("status") or "") in ("done", "error",
                                                 "timeout", "failed"):
                break
        rd = (done.get("route_decision") or {})
        check("router.ticket_decision",
              done.get("kind") == "answer"
              and rd.get("executor") == "answer"
              and rd.get("source") == "deterministic",
              {"kind": done.get("kind"), "status": done.get("status"),
               "route_decision": rd})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
