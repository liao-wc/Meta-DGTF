# -*- coding: utf-8 -*-
"""远程控制会话：一次性 token + 截图 + 鼠标/键盘输入 + 审计。

注意：App 默认只监听 127.0.0.1；要真远程，需用户自行用隧道/端口转发暴露，
本模块不擅自改监听地址。所有远程输入写 action_audit。
"""
from __future__ import annotations

import base64
import hashlib
import secrets
import time
from pathlib import Path

_TTL = 900.0
_SESSIONS = {}
_RATE_WINDOW_S = 60.0
_RATE_MAX_ACTIONS = 30


def _rate_check(rec: dict, cost: int = 1) -> dict:
    now = time.time()
    win = float(rec.get("rate_window") or 0)
    used = int(rec.get("rate_count") or 0)
    if now - win >= _RATE_WINDOW_S:
        rec["rate_window"] = now
        used = 0
    used += max(0, int(cost))
    rec["rate_count"] = used
    if used > _RATE_MAX_ACTIONS:
        return {"ok": False, "error": "rate_limited",
                "limit": _RATE_MAX_ACTIONS,
                "window_s": int(_RATE_WINDOW_S),
                "retry_after_s": max(1, int(_RATE_WINDOW_S - (now - rec["rate_window"])))}
    return {"ok": True, "used": used, "limit": _RATE_MAX_ACTIONS}


def _hash(tok: str) -> str:
    return hashlib.sha256(str(tok).encode("utf-8")).hexdigest()


def create_session(ttl: float = _TTL, label: str = "") -> dict:
    _cleanup()
    tok = "remote-" + secrets.token_urlsafe(32)
    now = time.time()
    _SESSIONS[_hash(tok)] = {
        "created": now, "expires": now + max(60.0, min(86400.0, float(ttl or _TTL))),
        "label": str(label or "")[:120], "calls": 0,
    }
    return {"ok": True, "control_token": tok, "expires_in": int(
        _SESSIONS[_hash(tok)]["expires"] - now),
        "note": "App 默认 127.0.0.1；远程需自建隧道。所有输入会写审计。"}


def _cleanup():
    now = time.time()
    for k, v in list(_SESSIONS.items()):
        if float(v.get("expires") or 0) <= now:
            _SESSIONS.pop(k, None)


def validate(tok: str):
    _cleanup()
    rec = _SESSIONS.get(_hash(str(tok or "")))
    if not rec:
        return None
    if float(rec.get("expires") or 0) <= time.time():
        _SESSIONS.pop(_hash(str(tok or "")), None)
        return None
    return rec


def status(tok: str = "") -> dict:
    if tok:
        rec = validate(tok)
        if not rec:
            return {"ok": False, "error": "invalid_or_expired"}
        return {"ok": True, "valid": True, "expires_in": int(
            rec["expires"] - time.time()), "calls": rec.get("calls", 0)}
    _cleanup()
    return {"ok": True, "active": len(_SESSIONS),
            "ttl_s": int(_TTL)}


def close(tok: str = "") -> dict:
    if tok:
        _SESSIONS.pop(_hash(tok), None)
        return {"ok": True, "closed": True}
    n = len(_SESSIONS)
    _SESSIONS.clear()
    return {"ok": True, "closed": n}


def screenshot(tok: str) -> dict:
    rec = validate(tok)
    if not rec:
        return {"ok": False, "error": "invalid_or_expired"}
    from dgtf_engine.sa import desktop
    r = desktop.capture("")
    if not r.get("ok"):
        return r
    _rl = _rate_check(rec, 1)
    if not _rl.get("ok"):
        return _rl
    rec["calls"] = int(rec.get("calls") or 0) + 1
    try:
        from dgtf_engine.sa.arch.action_governor import _audit
        _audit({"event": "remote_screenshot", "calls": rec["calls"]})
    except Exception:
        pass
    p = Path(r["path"])
    r["b64"] = base64.b64encode(p.read_bytes()).decode("ascii")
    r["mime"] = "image/png"
    return r


def input_actions(tok: str, actions: list) -> dict:
    rec = validate(tok)
    if not rec:
        return {"ok": False, "error": "invalid_or_expired"}
    from dgtf_engine.sa import desktop
    if not isinstance(actions, list):
        return {"ok": False, "error": "actions_required"}
    actions = actions[:80]
    _rl = _rate_check(rec, max(0, len(actions)))
    if not _rl.get("ok"):
        return _rl
    done = []
    for a in actions:
        if not isinstance(a, dict):
            continue
        op = str(a.get("op") or "")
        try:
            if op == "move":
                r = desktop.move(int(a.get("x") or 0), int(a.get("y") or 0))
            elif op == "click":
                r = desktop.click(int(a.get("x") or 0), int(a.get("y") or 0),
                                  str(a.get("button") or "left"),
                                  int(a.get("clicks") or 1))
            elif op == "scroll":
                r = desktop.scroll(int(a.get("amount") or 0))
            elif op == "type":
                r = desktop.type_text(str(a.get("text") or ""))
            elif op == "hotkey":
                r = desktop.hotkey(a.get("keys") or [])
            else:
                r = {"ok": False, "error": "unknown_op"}
            done.append({"op": op, "ok": bool(r.get("ok"))})
        except Exception as exc:  # noqa: BLE001
            done.append({"op": op, "ok": False,
                         "error": "%s: %s" % (type(exc).__name__,
                                               str(exc)[:160])})
    rec["calls"] = int(rec.get("calls") or 0) + len(done)
    try:
        from dgtf_engine.sa.arch.action_governor import _audit
        _audit({"event": "remote_input", "n": len(done),
                "ops": [{"op": x.get("op"), "ok": x.get("ok")} for x in done]})
    except Exception:
        pass
    return {"ok": all(x.get("ok") for x in done), "executed": done}
