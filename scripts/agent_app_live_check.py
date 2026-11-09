# -*- coding: utf-8 -*-
"""Agent 接入 App 的只读/轻量 live 自检。

默认只跑 dry，不产生真实 LLM 成本。用法：
    python scripts/agent_app_live_check.py
    python scripts/agent_app_live_check.py --base https://127.0.0.1:8765
    python scripts/agent_app_live_check.py --v2
"""
from __future__ import annotations

import argparse
import json
import ssl
import sys
import http.cookiejar
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://127.0.0.1:8765")
    ap.add_argument("--token", default="")
    ap.add_argument("--token-file", default="")
    ap.add_argument("--v2", action="store_true")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    if args.token:
        token = args.token.strip()
    elif args.token_file:
        token = Path(args.token_file).read_text(encoding="utf-8").strip()
    else:
        token = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
    ctx = ssl._create_unverified_context() if base.startswith("https://") else None
    jar = http.cookiejar.CookieJar()
    handlers = [urllib.request.HTTPCookieProcessor(jar)]
    if ctx is not None:
        handlers.append(urllib.request.HTTPSHandler(context=ctx))
    op = urllib.request.build_opener(*handlers)

    def req(path, data=None, headers=None, timeout=300):
        sep = "&" if "?" in path else "?"
        h = dict(headers or {})
        body = None
        if data is not None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            h["Content-Type"] = "application/json"
        url = base + path + sep + "t=" + token
        r = op.open(urllib.request.Request(
            url, data=body, headers=h,
            method="POST" if data is not None else "GET"), timeout=timeout)
        return r.status, r.read().decode("utf-8", "replace")

    checks = []
    st, body = req("/api/health")
    checks.append({"name": "app_health", "ok": st == 200 and '"ok": true' in body})
    st, body = req("/api/agent/team/health")
    h = json.loads(body) if st == 200 else {}
    checks.append({"name": "agent_health", "ok": st == 200 and bool(h.get("ok")),
                   "version": h.get("version"), "backends": h.get("backends")})
    st, body = req("/")
    checks.append({"name": "composer_entry", "ok": st == 200 and "id=\"pill-dgtf-agent\"" in body})
    checks.append({"name": "panel_config_entry", "ok": st == 200 and "id=\"dgtf-agent-config-btn\"" in body})
    st, body = req("/api/agent/config")
    cfg = json.loads(body) if st == 200 else {}
    checks.append({"name": "agent_config", "ok": st == 200 and bool(cfg.get("ok")),
                   "config": cfg.get("config")})
    st, body = req("/api/csrf")
    csrf = json.loads(body).get("csrf") if st == 200 else ""
    checks.append({"name": "csrf", "ok": bool(csrf)})
    if csrf:
        st, body = req("/api/agent/team/run",
                       {"question": "App live 自检", "backend": "dry", "rounds": 1},
                       {"X-CSRF-Token": csrf})
        d = json.loads(body) if st == 200 else {}
        team = d.get("team") or {}
        checks.append({"name": "dry_team", "ok": st == 200 and d.get("ok") and
                       (team.get("total") or {}).get("status") == "done",
                       "chain_order": team.get("chain_order")})
    if args.v2 and csrf:
        st, body = req("/api/agent/team/run",
                       {"question": "1+1等于几？", "backend": "v2",
                        "rounds": 1, "max_tokens": 8000},
                       {"X-CSRF-Token": csrf})
        d = json.loads(body) if st == 200 else {}
        team = d.get("team") or {}
        checks.append({"name": "v2_team", "ok": st == 200 and d.get("ok") and
                       (team.get("total") or {}).get("status") == "done",
                       "usage": d.get("usage"),
                       "chain_order": team.get("chain_order")})
    out = {"ok": all(c["ok"] for c in checks), "base": base, "checks": checks}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())