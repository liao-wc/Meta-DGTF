"""Super Agent guard: owns App + DSH health and malformed-response handling."""
from __future__ import annotations

import json
import re
import socket
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path

MALFORMED = ("MALFORMED_RESPONSE", "tool input is invalid JSON",
             "invalid JSON", "invalid tool arguments",
             "malformed tool result", "invalid JSON payload",
             "invalid tool payload", "invalid response payload")


def _d(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _state_path(root):
    return _d(root) / "super_agent_guard.json"


def _events_path(root):
    return _d(root) / "super_agent_guard_events.jsonl"


def _load_state(root):
    try:
        return json.loads(_state_path(root).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(root, rec):
    try:
        _state_path(root).write_text(
            json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _probe(url, timeout=3.5):
    last = False
    for _i in range(3):
        try:
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(url, timeout=timeout, context=ctx) as r:
                return bool(r.status < 500)
        except Exception:
            last = False
            time.sleep(0.1)
    return last


def _port_open(url, timeout=2.0):
    try:
        u = urllib.parse.urlparse(str(url or ""))
        host = u.hostname or "127.0.0.1"
        port = u.port or (443 if u.scheme == "https" else 80)
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def _dsh_url(root):
    try:
        return (_d(root) / "dsh_web_url.txt").read_text(
            encoding="utf-8").strip()
    except Exception:
        return ""


def _add_action(root, text):
    p = _d(root) / "improvement_actions.jsonl"
    try:
        rows = []
        if p.is_file():
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
        if any(str(x.get("signature")) == "guard:malformed"
               and str(x.get("status")) == "open" for x in rows):
            return None
        rec = {"id": "guard-malformed-" + str(int(time.time())),
               "proposal_id": "", "signature": "guard:malformed",
               "action": str(text)[:240], "status": "open",
               "at": time.time(), "source": "super_agent_guard"}
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
        return rec
    except Exception:
        return None


def remember_delegation(root, task, answer):
    """Write a delegated DSH result into Super Agent long-term memory."""
    try:
        from dgtf_super_agent.src.global_memory import GlobalMemory
        gm = GlobalMemory(root)
        task = "DSH委派：" + str(task or "").strip()[:300]
        ans = "DSH 执行结果：" + str(answer or "").strip()[:1800]
        if len(ans) <= len("DSH 执行结果："):
            return False
        return bool(gm.remember(task=task, answer=ans, channel="content",
                               quality=70, route="dsh_delegated"))
    except Exception:
        return False


def extract_delegation(messages):
    """Return (seq, task, answer) for the latest completed delegated DSH task."""
    last = None
    for m in messages or []:
        if str(m.get("role") or "") != "user":
            continue
        txt = str(m.get("text") or "")
        if "来自 Super Agent 委派任务" not in txt:
            continue
        task = txt.split("委派任务：", 1)[1] if "委派任务：" in txt else txt
        last = (int(m.get("seq") or 0), task)
    if not last:
        return None
    seq, task = last
    answer = ""
    for m in messages or []:
        try:
            mseq = int(m.get("seq") or 0)
        except Exception:
            mseq = 0
        if (mseq > seq and str(m.get("role") or "") == "assistant"):
            answer = str(m.get("text") or "")
    if not answer:
        return None
    return seq, task, answer


def needs_resume(messages, last_resume_seq=0):
    """True when the latest user turn has no assistant reply after recovery."""
    last_user = -1
    last_asst = -1
    for m in messages or []:
        try:
            seq = int(m.get("seq") or 0)
        except Exception:
            seq = 0
        role = str(m.get("role") or "")
        if role == "user" and seq > last_user:
            last_user = seq
        if role == "assistant" and seq > last_asst:
            last_asst = seq
    return last_user > last_asst and last_user > int(last_resume_seq or 0)


def needs_turn_retry(messages, was_running, running):
    """True when a DSH turn ended without any assistant reply for the last user."""
    if running or not was_running:
        return False
    last_user = -1
    last_asst = -1
    for m in messages or []:
        try:
            seq = int(m.get("seq") or 0)
        except Exception:
            seq = 0
        role = str(m.get("role") or "")
        if role == "user" and seq > last_user:
            last_user = seq
        if role == "assistant" and seq > last_asst:
            last_asst = seq
    return last_user > last_asst


def dsh_guard_hint(root, ttl=1800):
    state = _load_state(root)
    try:
        recent = time.time() - float(state.get("last_error_at") or 0) < ttl
    except Exception:
        recent = False
    if recent and int(state.get("malformed_count") or 0) > 0:
        return ("Super Agent 守护提示：最近出现 MALFORMED_RESPONSE / "
                "tool input is invalid JSON。请优先使用自然语言和简单工具参数；"
                "如工具调用失败，直接给出可验证结论，不要重复复杂 JSON。")
    return ""


def observe_error(root, kind, detail, source="super_agent"):
    """Record an error and classify malformed tool JSON for timely handling."""
    text = str(detail or "")
    malformed = any(k in text for k in MALFORMED) or (
        "malformed" in str(kind).lower())
    rec = {"ts": time.time(), "kind": str(kind or "error")[:80],
           "malformed": malformed, "source": str(source)[:80],
           "detail": text[:1200],
           "action": "retry_with_simple_prompt" if malformed else "record"}
    try:
        with open(_events_path(root), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    except Exception:
        pass
    state = _load_state(root)
    state["last_error_at"] = rec["ts"]
    state["last_error"] = rec["detail"][:500]
    state["last_kind"] = rec["kind"]
    state["malformed_count"] = int(state.get("malformed_count") or 0) + (
        1 if malformed else 0)
    state["action"] = rec["action"]
    _save_state(root, state)
    if malformed:
        rec["improvement_action"] = _add_action(
            root, "MALFORMED_RESPONSE：重试前使用简化自然语言提示，"
                  "避免复杂工具 JSON，失败时直接输出可验证结论。")
    return rec


def _goal_auto_resume(root, app_ok, dsh_ok):
    if not (app_ok and dsh_ok):
        return
    p = _d(root) / "super_agent_goal.json"
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return
    if (str(rec.get("phase") or "") != "paused"
            or str(rec.get("paused_reason") or "") != "error"):
        return
    rec["phase"] = "active"
    rec["auto_resumed_at"] = time.time()
    rec["resume_count"] = int(rec.get("resume_count") or 0) + 1
    rec.pop("paused_reason", None)
    try:
        p.write_text(json.dumps(rec, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    except Exception:
        pass


def tick(root, app_url="https://127.0.0.1:8765"):
    """Super Agent guard tick: check App and DSH, update ownership state."""
    tok = ""
    try:
        tok = (_d(root) / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        pass
    app_url = str(app_url).rstrip("/")
    if app_url.startswith("https://"):
        app_ok = _probe(app_url + "/api/health?t=" + tok)
    else:
        app_ok = _probe(app_url + "/api/health")
    dsh_ok = _port_open(_dsh_url(root)) if _dsh_url(root) else False
    state = _load_state(root)
    state.update({
        "owner": "super_agent",
        "dsh_guard_takeover": True,
        "app_ok": app_ok,
        "dsh_ok": dsh_ok,
        "checked_at": time.time(),
    })
    if not app_ok:
        state["app_error"] = "App health probe failed"
    else:
        state.pop("app_error", None)
    if not dsh_ok:
        state["dsh_error"] = "DSH Web probe failed"
    else:
        state.pop("dsh_error", None)
    _save_state(root, state)
    _goal_auto_resume(root, app_ok, dsh_ok)
    return state


def status(root):
    state = _load_state(root)
    events = []
    try:
        for line in _events_path(root).read_text(
                encoding="utf-8", errors="replace").splitlines()[-50:]:
            try:
                events.append(json.loads(line))
            except Exception:
                pass
    except Exception:
        pass
    return {"ok": True, "owner": "super_agent",
            "dsh_guard_takeover": True,
            "state": state, "events": events[-20:],
            "malformed_events": sum(1 for e in events if e.get("malformed"))}
