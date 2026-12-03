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


def _get(path, timeout=20, retries=3):
    """GET 带重试：DSH 高负载/App 重启时连接可能被重置。"""
    tok = _token()
    sep = "&" if "?" in path else "?"
    url = _base() + path + sep + "t=" + tok
    last = None
    for i in range(max(1, int(retries))):
        try:
            with urllib.request.urlopen(url, context=_ctx(), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i + 1 < retries:
                time.sleep(1.5 * (i + 1))
    raise last


def _post(path, payload, timeout=30, retries=1):
    """POST 默认不重试，避免重复提交任务；显式传 retries 时才重试。"""
    tok = _token()
    url = _base() + path + "?t=" + tok
    last = None
    for i in range(max(1, int(retries))):
        try:
            req = urllib.request.Request(
                url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, context=_ctx(), timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            if i + 1 < retries:
                time.sleep(1.5 * (i + 1))
    raise last


def isolated_root():
    p = _root() / "dgtf_memory" / "dsh_isolated_sessions"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _save_trace(session_id, task, status, answer="", meta_extra=None):
    d = isolated_root() / str(session_id)
    d.mkdir(parents=True, exist_ok=True)
    meta = {"session_id": str(session_id), "task": str(task or "")[:4000],
            "status": str(status or ""), "workspace": str(d),
            "project_root": str(_root()), "updated": time.time()}
    meta.update(meta_extra or {})
    (d / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def _save_session_snapshot(session_id):
    try:
        m = _get("/api/dsh/sessions/" + str(session_id) + "/messages?limit=200",
                 timeout=30)
    except Exception:
        return
    d = isolated_root() / str(session_id)
    d.mkdir(parents=True, exist_ok=True)
    (d / "messages.json").write_text(
        json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        rec = _get("/api/dsh/sessions/" + str(session_id) + "/records",
                   timeout=30)
        (d / "trace.json").write_text(
            json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def isolated_sessions(limit=50):
    rows = []
    for d in sorted(isolated_root().iterdir(), key=lambda x: x.stat().st_mtime,
                    reverse=True)[:max(1, int(limit or 50))]:
        if not d.is_dir():
            continue
        try:
            meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        except Exception:
            meta = {"session_id": d.name}
        rows.append(meta)
    return rows


def available(timeout=3):
    try:
        d = _get("/api/dsh/current/conversation", timeout=timeout)
        return bool(d.get("ok") and (d.get("active") or {}).get("session_id"))
    except Exception:
        return False


def healthy(timeout=4.0):
    """Deep health: RPC 真正可用才允许把任务交给 DSH。"""
    try:
        d = _get("/api/dsh/health?deep=1", timeout=timeout, retries=1)
    except Exception:
        return False
    if not isinstance(d, dict) or not d.get("ok"):
        return False
    rpc = d.get("rpc") or {}
    return bool(rpc.get("ok")) or str(d.get("state") or "") in (
        "ok", "ready", "degraded")


def session_info():
    try:
        return _get("/api/dsh/current/conversation", timeout=5)
    except Exception:
        return {}


def submit(task, timeout=240, poll=0.4):
    """Send task to current DSH, poll messages, return final answer."""
    text = str(task or "").strip()
    if not text:
        raise ValueError("task_required")
    before = 0
    try:
        before = int(_get("/api/dsh/current/messages?limit=1").get("as_of") or 0)
    except Exception:
        before = 0
    _t_submit = time.time()
    # ★ 用 now（立即插话）而不是 queue（排队）：DSH 空闲时等价，忙时不必干等。
    started = _post("/api/dsh/direct", {"task": text[:8000],
                                         "mode": "now"}, timeout=30)
    if not started.get("ok"):
        raise RuntimeError(str(started.get("error") or "dsh_submit_failed"))
    deadline = time.time() + max(10.0, float(timeout or 240))
    last = ""
    while time.time() < deadline:
        try:
            # limit 300→120：只关心最新一轮，payload 小一半、解析更快
            now = _get("/api/dsh/current/messages?limit=120", timeout=20)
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
    # ★ 耗时分解：submit_ms 是提交/排队，total_ms 是端到端；两者差 = DSH 执行耗时。
    _elapsed = int((time.time() - _t_submit) * 1000)
    return {"ok": True, "answer": last,
            "session_id": (session_info().get("active") or {}).get("session_id"),
            "mode": "current-session",
            "elapsed_ms": _elapsed, "poll_s": float(poll)}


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


def new_session():
    return _post("/api/dsh/sessions/new", {}, timeout=30)


def _headless_isolated(task, timeout=120, permission="read-only"):
    """DSH Web RPC 忙时的独立执行兜底：本机 dsh headless CLI。

    不占用当前 DSH GUI 会话；仍由 SA 发起、结果归 SA。
    """
    to = max(20, min(240, int(timeout or 120)))
    d = _post("/api/dsh/headless/run", {
        "task": str(task or "")[:8000], "timeout": to,
        "permission": str(permission or "read-only"),
        "effort": "low"}, timeout=to + 30, retries=1)
    if not d.get("ok") or not str(d.get("text") or "").strip():
        raise RuntimeError("dsh_headless_failed: " + str(
            d.get("error") or "empty_answer")[:300])
    sid = str(d.get("session_id") or "headless-" + str(int(time.time())))
    txt = str(d.get("text") or "").strip()
    drec = _save_trace(sid, task, "done", txt,
                       {"answer": txt[:4000],
                        "mode": "headless-cli-fallback"})
    return {"ok": True, "answer": txt, "session_id": sid,
            "isolated": True, "mode": "headless-cli-fallback",
            "workspace": str(drec),
            "fallback": "dsh_web_rpc_busy"}


def submit_isolated(task, timeout=240, poll=0.8, backend="super_agent",
                    permission="read-only"):
    """Run task in an isolated session. Default: Super Agent, not DSH model."""
    text = str(task or "").strip()
    if not text:
        raise ValueError("task_required")
    if str(backend or "super_agent") != "dsh":
        from dgtf_engine.sa.isolated_worker import run_isolated
        return run_isolated(text, _root(), timeout=timeout,
                            permission=permission)
    try:
        ns = new_session()
    except Exception as _exc_ns:
        # Web RPC busy/timeout：改走本机 headless CLI，不阻塞用户当前会话。
        try:
            return _headless_isolated(text, timeout=timeout,
                                      permission=permission)
        except Exception as _exc_hl:
            raise RuntimeError("dsh_new_session_failed: %s; %s" % (
                str(_exc_ns)[:160], str(_exc_hl)[:160])) from _exc_ns
    if not ns.get("ok") or not ns.get("session_id"):
        try:
            return _headless_isolated(text, timeout=timeout,
                                      permission=permission)
        except Exception as _exc_hl2:
            raise RuntimeError("dsh_new_session_failed: %s; %s" % (
                str(ns.get("error") or "")[:160], str(_exc_hl2)[:160]))
    sid = str(ns.get("session_id"))
    # 隔离会话也归 SA 托管，不因由 DSH 执行而产生独立 owner。
    try:
        from dgtf_engine.sa import external_sessions as _es
        _es.adopt(sid, title=text[:120], source="dsh-isolated",
                  conversation_id=sid)
    except Exception:  # noqa: BLE001
        pass
    _save_trace(sid, text, "running")
    try:
        prompt = _post("/api/dsh/sessions/prompt",
                       {"session_id": sid, "task": text[:8000],
                        "mode": "queue"}, timeout=30)
    except Exception as _exc_pr:
        try:
            return _headless_isolated(text, timeout=timeout,
                                      permission=permission)
        except Exception as _exc_hl3:
            raise RuntimeError("dsh_prompt_failed: %s; %s" % (
                str(_exc_pr)[:160], str(_exc_hl3)[:160])) from _exc_pr
    if not prompt.get("ok"):
        try:
            return _headless_isolated(text, timeout=timeout,
                                      permission=permission)
        except Exception as _exc_hl4:
            raise RuntimeError("dsh_prompt_failed: %s; %s" % (
                str(prompt.get("error") or "")[:160], str(_exc_hl4)[:160]))
    deadline = time.time() + max(15.0, float(timeout or 240))
    last = ""
    while time.time() < deadline:
        try:
            m = _get("/api/dsh/sessions/" + sid + "/messages?limit=200",
                     timeout=30)
        except Exception:
            time.sleep(poll)
            continue
        for row in (m.get("messages") or []):
            if str(row.get("role") or "") == "assistant":
                txt = str(row.get("text") or "").strip()
                if txt:
                    last = txt
        if last and not bool(m.get("running")):
            break
        time.sleep(max(0.2, float(poll or 0.8)))
    if not last:
        _save_trace(sid, text, "timeout")
        _save_session_snapshot(sid)
        raise RuntimeError("dsh_isolated_timeout")
    _save_session_snapshot(sid)
    d = _save_trace(sid, text, "done", last,
                    {"answer": last[:4000]})
    return {"ok": True, "answer": last, "session_id": sid,
            "isolated": True, "mode": "isolated-session",
            "workspace": str(d)}


def cancel_isolated(session_id):
    try:
        return _post("/api/dsh/sessions/" + str(session_id) + "/cancel", {},
                     timeout=15)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
