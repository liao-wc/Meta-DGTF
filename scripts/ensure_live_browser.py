# -*- coding: utf-8 -*-
"""Ensure the single fixed visible App browser is alive; restart only if dead."""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:9223"
PIDFILE = ROOT / "docs" / "live_browser_server.pid"


def status():
    try:
        with urllib.request.urlopen(BASE + "/status", timeout=5) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def focus():
    """Bring the Meta-DGTF Edge window to the foreground (Windows)."""
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        found = []
        EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND,
                                      wintypes.LPARAM)

        def _cb(hwnd, _):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                if "Meta-DGTF" in buf.value:
                    found.append((hwnd, buf.value))
            return True

        user32.EnumWindows(EnumProc(_cb), 0)
        if not found:
            return {"ok": False, "error": "window_not_found"}
        hwnd, title = found[0]
        user32.ShowWindow(hwnd, 9)
        user32.SetForegroundWindow(hwnd)
        return {"ok": True, "title": title}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _pid_alive(pid):
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "PID eq %d" % int(pid), "/FO", "CSV"],
            stderr=subprocess.DEVNULL, timeout=10)
        return str(pid).encode() in out
    except Exception:
        return False


def _kill_pid(pid):
    try:
        subprocess.run(["taskkill", "/F", "/PID", str(int(pid))],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=10)
    except Exception:
        pass


def _port_pids():
    pids = set()
    try:
        out = subprocess.check_output(["netstat", "-ano", "-p", "tcp"],
                                      stderr=subprocess.DEVNULL, timeout=15)
        for line in out.decode("utf-8", "replace").splitlines():
            if ":9223 " in line and "LISTENING" in line.upper():
                parts = line.split()
                if parts:
                    try:
                        pids.add(int(parts[-1]))
                    except Exception:
                        pass
    except Exception:
        pass
    return pids


def _cleanup_stale():
    pids = set(_port_pids())
    try:
        pids.add(int(PIDFILE.read_text(encoding="utf-8").strip() or 0))
    except Exception:
        pass
    for pid in pids:
        if pid and pid != __import__("os").getpid():
            _kill_pid(pid)
    try:
        PIDFILE.unlink()
    except Exception:
        pass
    deadline = time.time() + 6
    while time.time() < deadline and _port_pids():
        time.sleep(0.5)


def _launch_and_wait():
    p = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts" / "live_browser_server.py")],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=(0x08000000 if sys.platform.startswith("win") else 0))
    for _ in range(50):
        time.sleep(0.5)
        st = status()
        if st and st.get("ok"):
            return p, st
        if p.poll() is not None:
            break
    return p, None


def _maximize():
    try:
        data = json.dumps({}).encode("utf-8")
        req = urllib.request.Request(
            BASE + "/maximize", data=data,
            headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=5).read()
    except Exception:
        pass


def unpin():
    """Do not force the browser above other windows."""
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        found = []
        EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND,
                                      wintypes.LPARAM)

        def _cb(hwnd, _):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                if "Meta-DGTF" in buf.value:
                    found.append(hwnd)
            return True

        user32.EnumWindows(EnumProc(_cb), 0)
        for hwnd in found:
            user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
        return {"ok": bool(found), "windows": len(found)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def ensure():
    unpin()
    st = status()
    if st and st.get("ok"):
        _maximize()
        return {"ok": True, "running": True, "status": st, "restarted": False}
    _cleanup_stale()
    last_pid = None
    for _ in range(2):
        p, st = _launch_and_wait()
        last_pid = p.pid
        if st and st.get("ok"):
            _maximize()
            return {"ok": True, "running": True, "pid": p.pid,
                    "status": st, "restarted": True}
        _cleanup_stale()
    return {"ok": False, "running": False, "pid": last_pid}


if __name__ == "__main__":
    print(json.dumps(ensure(), ensure_ascii=False))
