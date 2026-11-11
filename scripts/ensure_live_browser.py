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


def ensure():
    focus()
    st = status()
    if not (st and st.get("ok")):
        pf = ROOT / "docs" / "live_browser_server.pid"
        try:
            pid = int(pf.read_text(encoding="utf-8").strip() or 0)
            if pid:
                import os as _os
                try:
                    _os.kill(pid, 9)
                except Exception:
                    pass
        except Exception:
            pass
        try:
            pf.unlink()
        except Exception:
            pass
    if st and st.get("ok"):
        try:
            data = json.dumps({}).encode("utf-8")
            req = urllib.request.Request(
                "http://127.0.0.1:9223/fullscreen", data=data,
                headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=5).read()
        except Exception:
            pass
    if st and st.get("ok"):
        return {"ok": True, "running": True, "status": st, "restarted": False}
    p = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts" / "live_browser_server.py")],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=(0x00000008 if sys.platform.startswith("win") else 0))
    for _ in range(40):
        time.sleep(0.5)
        st = status()
        if st and st.get("ok"):
            return {"ok": True, "running": True, "pid": p.pid,
                    "status": st, "restarted": True}
    return {"ok": False, "running": False, "pid": p.pid}


if __name__ == "__main__":
    print(json.dumps(ensure(), ensure_ascii=False))
