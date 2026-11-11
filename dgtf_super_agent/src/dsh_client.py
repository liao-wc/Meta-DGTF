"""Bridge that lets Super Agent delegate a task to the current DSH session."""
from __future__ import annotations

import json
import ssl
import time
import urllib.request
from pathlib import Path


def _root():
    return Path(__file__).resolve().parents[2]


def _base():
    import os
    return str(os.getenv("DGTF_APP_BASE") or "https://127.0.0.1:8765").rstrip("/")


def _token():
    try:
        return (_root() / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        return ""


def _ctx():
    try:
        return ssl._create_unverified_context()
    except Exception:
        return None


def _get(path, timeout=20):
    tok = _token()
    sep = "&" if "?" in path else "?"
    url = _base() + path + sep + "t=" + tok
    with urllib.request.urlopen(url, context=_ctx(), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _post(path, payload, timeout=30):
    tok = _token()
    url = _base() + path + "?t=" + tok
    req = urllib.request.Request(
        url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, context=_ctx(), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def available(timeout=3):
    try:
        d = _get("/api/dsh/current/conversation", timeout=timeout)
        return bool(d.get("ok") and (d.get("active") or {}).get("session_id"))
    except Exception:
        return False


def session_info():
    try:
        return _get("/api/dsh/current/conversation", timeout=5)
    except Exception:
        return {}


def submit(task, timeout=240, poll=0.7):
    """Send task to current DSH, poll messages, return final answer."""
    text = str(task or "").strip()
    if not text:
        raise ValueError("task_required")
    before = 0
    try:
        before = int(_get("/api/dsh/current/messages?limit=1").get("as_of") or 0)
    except Exception:
        before = 0
    started = _post("/api/dsh/current", {"task": text[:8000],
                                         "mode": "queue"}, timeout=30)
    if not started.get("ok"):
        raise RuntimeError(str(started.get("error") or "dsh_submit_failed"))
    deadline = time.time() + max(10.0, float(timeout or 240))
    last = ""
    while time.time() < deadline:
        try:
            now = _get("/api/dsh/current/messages?limit=300", timeout=30)
        except Exception:
            time.sleep(poll)
            continue
        for m in (now.get("messages") or []):
            try:
                if int(m.get("seq") or 0) <= before:
                    continue
            except Exception:
                continue
            if str(m.get("role") or "") == "assistant":
                txt = str(m.get("text") or "").strip()
                if txt:
                    last = txt
        if last and not bool(now.get("running")):
            break
        time.sleep(max(0.2, float(poll or 0.7)))
    if not last:
        raise RuntimeError("dsh_timeout")
    return {"ok": True, "answer": last,
            "session_id": (session_info().get("active") or {}).get("session_id"),
            "mode": "current-session"}


def cancel():
    try:
        return _post("/api/dsh/current/cancel", {}, timeout=15)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def status():
    info = session_info()
    active = info.get("active") or {}
    return {"ok": bool(info.get("ok")), "session_id": active.get("session_id"),
            "title": active.get("title"), "active": active}
