# -*- coding: utf-8 -*-
"""Minimal App-side persistent PowerShell sessions."""
from __future__ import annotations
import subprocess, threading, time, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = threading.Lock()
SESSIONS = {}
MAX_SESSIONS = 5
IDLE_SECONDS = 1800
CLEANUP_STARTED = False


class ShellSession:
    def __init__(self):
        self.id = "sh-" + uuid.uuid4().hex[:10]
        self.proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-NoLogo", "-Command", "-"],
            cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", bufsize=1)
        self.buf = ""
        self.lock = threading.Lock()
        self.last = time.time()
        self.closed = False
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        try:
            while True:
                chunk = self.proc.stdout.read(1)
                if not chunk:
                    break
                with self.lock:
                    self.buf += chunk
                    if len(self.buf) > 200000:
                        self.buf = self.buf[-120000:]
        except Exception:
            pass

    def send(self, command):
        if self.closed or self.proc.poll() is not None:
            return False
        try:
            self.proc.stdin.write(str(command) + "\n")
            self.proc.stdin.flush()
            self.last = time.time()
            return True
        except Exception:
            return False

    def read(self, offset=0):
        self.last = time.time()
        with self.lock:
            data = self.buf
        try:
            off = max(0, int(offset or 0))
        except Exception:
            off = 0
        if off > len(data):
            off = 0
        return data[off:], len(data)

    def close(self):
        self.closed = True
        try:
            self.proc.terminate()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=2)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass


def cleanup_once(idle_seconds=None):
    idle = float(idle_seconds if idle_seconds is not None else IDLE_SECONDS)
    now = time.time()
    expired = []
    with LOCK:
        for sid, s in list(SESSIONS.items()):
            if now - float(s.last or 0) > idle:
                expired.append(s)
                SESSIONS.pop(sid, None)
    for s in expired:
        s.close()
    return len(expired)


def _cleanup_loop():
    while True:
        time.sleep(60)
        try:
            cleanup_once()
        except Exception:
            pass


def start_cleanup():
    global CLEANUP_STARTED
    if CLEANUP_STARTED:
        return
    CLEANUP_STARTED = True
    threading.Thread(target=_cleanup_loop, daemon=True).start()


def open_session():
    with LOCK:
        if len(SESSIONS) >= MAX_SESSIONS:
            oldest = min(SESSIONS.values(), key=lambda x: x.last)
            SESSIONS.pop(oldest.id, None)
            oldest.close()
        s = ShellSession()
        SESSIONS[s.id] = s
    return {"ok": True, "id": s.id}


def send(sid, command):
    with LOCK:
        s = SESSIONS.get(str(sid or ""))
    if not s:
        return {"ok": False, "error": "not_found"}
    ok = s.send(command)
    return {"ok": ok, "error": "" if ok else "not_running"}


def read(sid, offset=0):
    with LOCK:
        s = SESSIONS.get(str(sid or ""))
    if not s:
        return {"ok": False, "error": "not_found"}
    data, pos = s.read(offset)
    return {"ok": True, "output": data, "offset": pos}


def close(sid):
    with LOCK:
        s = SESSIONS.pop(str(sid or ""), None)
    if s:
        s.close()
    return {"ok": True}


start_cleanup()
