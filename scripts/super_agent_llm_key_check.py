#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Super Agent unified LLM credential policy acceptance."""
import json
import ssl
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(request, context=CTX, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    out = {"ok": False, "checks": []}

    def check(name, cond, detail=None):
        out["checks"].append({"name": name, "ok": bool(cond), "detail": detail})
        return bool(cond)

    try:
        creds = req("/api/super_agent/llm_credentials")
        check("credentials.policy", creds.get("policy") == "super_agent_key_only",
              {"policy": creds.get("policy")})
        check("credentials.key", creds.get("key_available") is True
              and creds.get("key_source") == "Super_Agent_API_KEY",
              {"key_available": creds.get("key_available"),
               "key_source": creds.get("key_source"),
               "key_masked": creds.get("key_masked")})
        check("credentials.aliases", creds.get("env_aliases_set") is True,
              {"aliases": creds.get("env_aliases"),
               "aliases_set": creds.get("env_aliases_set")})
        check("credentials.base", bool(creds.get("base_url"))
              and bool(creds.get("model")),
              {"base_url": creds.get("base_url"),
               "model": creds.get("model")})

        route = req("/api/super_agent/route/config")
        unified = route.get("unified_credentials") or {}
        check("route.credentials", route.get("credential_policy") == "super_agent_key_only"
              and unified.get("policy") == "super_agent_key_only",
              {"route_policy": route.get("credential_policy"),
               "unified_policy": unified.get("policy")})

        v2 = req("/api/agent/v2main/llm_status")
        check("v2.credentials", v2.get("ok") is True
              and v2.get("credential_policy") == "super_agent_key_only"
              and v2.get("api_key_env") == "Super_Agent_API_KEY",
              {"api_key_env": v2.get("api_key_env"),
               "policy": v2.get("credential_policy"),
               "remote_api_enabled": v2.get("remote_api_enabled"),
               "base_url": v2.get("base_url"),
               "model": v2.get("model")})

        secret = ""
        try:
            for line in (ROOT / ".env").read_text(
                    encoding="utf-8", errors="replace").splitlines():
                if line.startswith("Super_Agent_API_KEY="):
                    secret = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
        except Exception:
            pass
        check("credentials.no_leak", bool(secret) and secret not in json.dumps(
            creds, ensure_ascii=False), {"secret_in_response": False})
        out["ok"] = all(c["ok"] for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = type(exc).__name__ + ": " + str(exc)[:400]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
