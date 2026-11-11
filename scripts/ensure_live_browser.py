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


def ensure():
    st = status()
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
