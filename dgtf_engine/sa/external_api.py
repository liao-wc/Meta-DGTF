# -*- coding: utf-8 -*-
"""External API assistance for Super Agent.

The default deepseek provider deliberately uses the Super Agent's own key and
base URL (dgtf_app.llm_credentials), not a separate external key.  Additional
providers can be declared in capabilities/external_apis.json.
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
_SA_NAMES = ("deepseek", "sa", "super_agent")


def load_config() -> dict:
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"providers": {}}


def providers() -> dict:
    return dict(load_config().get("providers") or {})


def _creds():
    try:
        from dgtf_app import llm_credentials as _lc
        return _lc
    except Exception:
        return None


def _sa_key() -> str:
    lc = _creds()
    if lc is None:
        return ""
    try:
        return str(lc.api_key() or "").strip()
    except Exception:
        return ""


def _sa_base() -> str:
    lc = _creds()
    if lc is None:
        try:
            from dgtf_app import local_only as _lo
            if _lo.enabled():
                return _lo.local_base()
        except Exception:  # noqa: BLE001
            pass
        return "https://api.deepseek.com/v1"
    try:
        return str(lc.base_url() or "").rstrip("/")
    except Exception:
        try:
            from dgtf_app import local_only as _lo
            if _lo.enabled():
                return _lo.local_base()
        except Exception:  # noqa: BLE001
            pass
        return "https://api.deepseek.com/v1"


def _sa_model() -> str:
    lc = _creds()
    if lc is None:
        return "deepseek-chat"
    try:
        return str(lc.model() or "deepseek-chat")
    except Exception:
        return "deepseek-chat"


def status() -> dict:
    out = {}
    for name, p in providers().items():
        sa = name in _SA_NAMES
        env = str(p.get("auth_env") or "")
        out[name] = {"type": p.get("type") or "http",
                     "base_url": _sa_base() if sa else (p.get("base_url") or ""),
                     "auth": "super_agent_key" if sa else ("env:" + env if env else "none"),
                     "configured": bool(_sa_key()) if sa else (bool(env) and bool(os.getenv(env)))}
    lc = _creds()
    meta = {}
    try:
        meta = lc.public_status() if lc is not None else {}
    except Exception:
        meta = {}
    return {"schema": "meta_dgtf.external_apis.v1",
            "config": str(CONFIG_PATH),
            "sa_key": {"available": bool(_sa_key()),
                       "source": meta.get("key_source") or "",
                       "masked": meta.get("key_masked") or "",
                       "base_url": _sa_base(), "model": _sa_model()},
            "providers": out}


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
    name = str(provider or "")
    p = providers().get(name, {})
    if not p:
        return {"ok": False, "error": "unknown_provider:" + name}
    sa = name in _SA_NAMES
    base = _sa_base() if sa else str(p.get("base_url") or "")
    if str(path or "").startswith("http://") or str(path or "").startswith("https://"):
        url = str(path)
    else:
        url = base.rstrip("/") + "/" + (str(path or "").lstrip("/") or "chat/completions" if sa else str(path or "").lstrip("/"))
    if query:
        sep = "&" if "?" in url else "?"
        url += sep + urllib.parse.urlencode(query)
    hdrs = dict(headers or {})
    if sa:
        key = _sa_key()
        if key:
            hdrs.setdefault("Authorization", "Bearer " + key)
    else:
        env = str(p.get("auth_env") or "")
        if env and os.getenv(env):
            hdrs.setdefault("Authorization", "Bearer " + str(os.getenv(env)))
    hdrs.setdefault("User-Agent", "Meta-DGTF-SuperAgent/1.0")
    return _request_json(url, method=method, headers=hdrs, body=body,
                         timeout=timeout)


def chat(prompt: str, provider: str = "deepseek",
         model: str = "", max_tokens: int = 256,
         temperature: float = 0.0) -> dict:
    name = str(provider or "deepseek")
    p = providers().get(name, {})
    if not p:
        return {"ok": False, "error": "unknown_provider:" + name}
    sa = name in _SA_NAMES
    path = str(p.get("chat_path") or "/chat/completions")
    if sa:
        path = "/chat/completions"
    body = {"model": model or (_sa_model() if sa else str(p.get("model") or "deepseek-chat")),
            "messages": [{"role": "user", "content": str(prompt or "")}],
            "max_tokens": int(max_tokens or 256),
            "temperature": float(temperature or 0.0)}
    res = request(name, path, method="POST", body=body,
                  timeout=float(p.get("timeout") or 30))
    if not res.get("ok"):
        return {"ok": False, "error": res.get("error") or "http_error"}
    data = res.get("data") or {}
    try:
        content = data["choices"][0]["message"]["content"]
    except Exception:
        content = ""
    return {"ok": bool(content), "content": str(content or ""),
            "provider": name, "model": body["model"], "raw": data}
