# -*- coding: utf-8 -*-
"""External API assistance for Super Agent.

Providers are declared in capabilities/external_apis.json. Keys are read from
environment variables (never stored in the repo). The generic request path lets
the model call any configured HTTP API; the chat path reuses an
OpenAI-compatible endpoint for intent classification / fallback assistance.
"""
from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_PATH = ROOT / "capabilities" / "external_apis.json"


def load_config() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"providers": {}}


def providers() -> dict:
    return dict(load_config().get("providers") or {})


def status() -> dict:
    out = {}
    for name, p in providers().items():
        env = str(p.get("auth_env") or "")
        out[name] = {"type": p.get("type") or "http",
                     "base_url": p.get("base_url") or "",
                     "auth_env": env,
                     "configured": bool(env) and bool(os.getenv(env))}
    return {"schema": "meta_dgtf.external_apis.v1",
            "config": str(CONFIG_PATH), "providers": out}


def _request_json(url: str, method: str = "GET", headers: dict = None,
                  body=None, timeout: float = 30.0) -> dict:
    data = None
    hdrs = dict(headers or {})
    if body is not None:
        if isinstance(body, (dict, list)):
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        else:
            data = str(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=hdrs,
                                 method=str(method or "GET").upper())
    try:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=max(1.0, float(timeout)),
                                    context=ctx) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw)
            except Exception:
                parsed = raw
            return {"ok": True, "status": resp.status, "data": parsed,
                    "url": url}
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read().decode("utf-8", errors="replace")
        except Exception:
            raw = ""
        return {"ok": False, "status": exc.code, "error": raw[:1000],
                "url": url}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": 0,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:300]),
                "url": url}


def request(provider: str = "", path: str = "", method: str = "GET",
            headers: dict = None, body=None, timeout: float = 30.0,
            query: dict = None) -> dict:
    p = providers().get(str(provider or ""), {})
    if not p:
        return {"ok": False, "error": "unknown_provider:" + str(provider or "")}
    base = str(p.get("base_url") or "")
    if str(path or "").startswith("http://") or str(path or "").startswith("https://"):
        url = str(path)
    else:
        url = base.rstrip("/") + "/" + str(path or "").lstrip("/")
    if query:
        sep = "&" if "?" in url else "?"
        url += sep + urllib.parse.urlencode(query)
    hdrs = dict(headers or {})
    env = str(p.get("auth_env") or "")
    if env and os.getenv(env):
        hdrs.setdefault("Authorization", "Bearer " + str(os.getenv(env)))
    hdrs.setdefault("User-Agent", "Meta-DGTF-SuperAgent/1.0")
    return _request_json(url, method=method, headers=hdrs, body=body,
                         timeout=timeout)


def chat(prompt: str, provider: str = "deepseek",
         model: str = "", max_tokens: int = 256,
         temperature: float = 0.0) -> dict:
    p = providers().get(str(provider or ""), {})
    if not p:
        return {"ok": False, "error": "unknown_provider:" + str(provider or "")}
    path = str(p.get("chat_path") or "/chat/completions")
    body = {"model": model or str(p.get("model") or "deepseek-chat"),
            "messages": [{"role": "user", "content": str(prompt or "")}],
            "max_tokens": int(max_tokens or 256),
            "temperature": float(temperature or 0.0)}
    res = request(provider, path, method="POST", body=body,
                  timeout=float(p.get("timeout") or 30))
    if not res.get("ok"):
        return {"ok": False, "error": res.get("error") or "http_error"}
    data = res.get("data") or {}
    try:
        content = data["choices"][0]["message"]["content"]
    except Exception:
        content = ""
    return {"ok": bool(content), "content": str(content or ""),
            "provider": provider, "raw": data}
