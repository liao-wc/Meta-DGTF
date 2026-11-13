# -*- coding: utf-8 -*-
"""Tail DSH's live assistant stream (WebSocket remote.mux) for App.

DSH's durable session/page only exposes committed step records. The GUI's live
token stream is carried by session/follow over the gateway remote mux. This
module keeps one daemon connection and exposes per-step snapshots for App.
"""
from __future__ import annotations

import json
import threading
import time
import uuid

try:  # websocket-client is an optional host dependency
    import websocket  # type: ignore
except Exception:  # noqa: BLE001
    websocket = None

_MAX_TEXT = 8000
_MAX_STEPS = 6
_LOCK = threading.Lock()
_STATE = {
    "active": False, "text": "", "reasoning": "", "tool": "",
    "tool_args": "", "turn": 0, "step": 0, "updated": 0.0,
    "error": "", "connected": False, "target": "", "steps": [],
}
_STEPS = []
_THREAD = None
_STOP = False
_TARGET = ""


def _reset_locked():
    _STEPS.clear()
    _STATE.update({"active": False, "text": "", "reasoning": "",
                   "tool": "", "tool_args": "", "turn": 0,
                   "step": 0, "steps": []})


def _start_step_locked(turn, step):
    key = "%s:%s" % (turn, step)
    # 新步骤开始：上一段流式内容结束，由 durable 事件接管。
    _STEPS.clear()
    now = time.time()
    entry = {"key": key, "turn": turn, "step": step,
             "reasoning": "", "text": "", "tool": "",
             "tool_args": "", "active": True,
             "started_at": now, "updated_at": now}
    _STEPS.append(entry)
    return entry


def _end_step_locked():
    _STEPS.clear()


def snapshot():
    with _LOCK:
        st = dict(_STATE)
        # 只返回仍在流式生成的步骤；结束后由 durable 事件接管。
        st["steps"] = [dict(x) for x in _STEPS if x.get("active")]
    age = 0
    if st.get("updated"):
        age = int(max(0.0, time.time() - float(st["updated"])) * 1000)
    st["age_ms"] = age
    st["ok"] = bool(websocket)
    return st


def started():
    with _LOCK:
        return bool(_THREAD is not None and _THREAD.is_alive())


def _note_error(msg):
    with _LOCK:
        _STATE["error"] = str(msg or "")[:240]
        _STATE["connected"] = False
        _STATE["updated"] = time.time()


def _handle_frame(frame):
    if not isinstance(frame, dict):
        return
    typ = str(frame.get("type") or "")
    with _LOCK:
        now = time.time()
        _STATE["updated"] = now
        if typ == "start":
            turn = int(frame.get("turn") or 0)
            step = int(frame.get("step") or 0)
            _start_step_locked(turn, step)
            _STATE.update({"active": True, "turn": turn, "step": step,
                           "text": "", "reasoning": "", "tool": "",
                           "tool_args": ""})
            _STATE["steps"] = [dict(x) for x in _STEPS if x.get("active")]
            return
        if typ == "chunk":
            chunk = frame.get("chunk") or {}
            ctype = str(chunk.get("type") or "")
            if not _STEPS:
                _start_step_locked(_STATE.get("turn") or 0,
                                   _STATE.get("step") or 0)
            entry = _STEPS[-1]
            entry["updated_at"] = time.time()
            if ctype == "text-delta":
                entry["text"] = (entry["text"] + str(chunk.get("text") or ""))[-_MAX_TEXT:]
                _STATE["text"] = entry["text"]
            elif ctype == "reasoning-delta":
                entry["reasoning"] = (entry["reasoning"]
                                      + str(chunk.get("text") or ""))[-_MAX_TEXT:]
                _STATE["reasoning"] = entry["reasoning"]
            elif ctype == "tool-call-delta":
                name = str(chunk.get("name") or "")
                if name:
                    entry["tool"] = name
                    _STATE["tool"] = name
                entry["tool_args"] = (entry["tool_args"]
                                      + str(chunk.get("argumentsDelta") or ""))[-_MAX_TEXT:]
                _STATE["tool_args"] = entry["tool_args"]
            _STATE["steps"] = [dict(x) for x in _STEPS if x.get("active")]
            return
        if typ == "end":
            _end_step_locked()
            _STATE.update({"active": False, "text": "", "reasoning": "",
                           "tool": "", "tool_args": "", "steps": []})
            return


def _handle_value(value):
    if not isinstance(value, dict):
        return
    typ = str(value.get("type") or "")
    if typ in ("assistant-stream", "notification"):
        frame = value.get("frame") or value.get("notification") or {}
        _handle_frame(frame)
    elif typ == "snapshot":
        baseline = value.get("assistantStream") or {}
        stream = baseline.get("activeAttempt", {}).get("stream") if isinstance(baseline, dict) else None
        if isinstance(stream, list) and stream:
            for frame in stream:
                _handle_frame(frame)


def _run(base, cookie_name, cookie_value):
    global _THREAD, _TARGET
    with _LOCK:
        sid = _TARGET
    ws_url = (base.replace("https://", "wss://").replace("http://", "ws://")
              .rstrip("/") + "/api/remote.mux")
    while not _STOP:
        try:
            ws = websocket.create_connection(
                ws_url, timeout=10, origin=base,
                cookie="%s=%s" % (cookie_name, cookie_value))
            ws.settimeout(3)
            stream_id = str(uuid.uuid4())
            ws.send(json.dumps({
                "type": "open", "streamId": stream_id,
                "endpoint": "session/follow",
                "payload": {"args": {"request": {
                    "address": {"kind": "session", "sessionId": sid},
                    "activate": True, "assistantStream": True}}},
            }))
            with _LOCK:
                _STATE["connected"] = True
                _STATE["error"] = ""
                _STATE["target"] = sid
            while not _STOP:
                try:
                    msg = ws.recv()
                except Exception as exc:  # timeout / close
                    if "timed out" in str(exc).lower():
                        continue
                    raise
                if not msg:
                    continue
                try:
                    d = json.loads(msg)
                except Exception:
                    continue
                if d.get("streamId") != stream_id:
                    continue
                if d.get("type") == "item":
                    _handle_value(d.get("value"))
                elif d.get("type") == "error":
                    err = d.get("error") or {}
                    _note_error(err.get("message") or "stream error")
                    break
                elif d.get("type") == "end":
                    break
            try:
                ws.close()
            except Exception:
                pass
        except Exception as exc:  # noqa: BLE001
            _note_error(exc)
        with _LOCK:
            _STATE["connected"] = False
        if _STOP:
            break
        time.sleep(2.0)


def ensure_started(base, cookie_name, cookie_value, session_id):
    global _THREAD, _STOP, _TARGET
    sid = str(session_id or "")
    if not sid:
        return False
    if websocket is None:
        _note_error("websocket-client not installed")
        return False
    with _LOCK:
        if _THREAD is not None and _THREAD.is_alive() and _TARGET == sid:
            return True
        _STOP = True
        old = _THREAD
    if old is not None and old.is_alive():
        old.join(timeout=1.5)
    with _LOCK:
        _TARGET = sid
        _STOP = False
        _THREAD = threading.Thread(
            target=_run, args=(base, cookie_name, cookie_value),
            daemon=True, name="dgtf-dsh-stream")
        _THREAD.start()
        return True
