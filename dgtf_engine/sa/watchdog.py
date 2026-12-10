# -*- coding: utf-8 -*-
"""SA online watchdog: check App health and restart if it is down."""
from __future__ import annotations

import json
import os
import ssl
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOKEN = ROOT / "dgtf_memory" / ".access_token"
BASE = "https://127.0.0.1:8765"
PYTHONW = r"C:\Users\18432\AppData\Local\Programs\Python\Python313\pythonw.exe"
STATE = ROOT / "dgtf_memory" / "self" / "watchdog_state.json"


def _ctx():
    return ssl._create_unverified_context()


def _token() -> str:
    try:
        return TOKEN.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def health() -> dict:
    try:
        url = BASE + "/api/health?t=" + _token()
        with urllib.request.urlopen(url, context=_ctx(), timeout=8) as r:
            return {"ok": True, "health": json.loads(r.read().decode())}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def _write_state(d: dict):
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _stale_pids() -> list:
    try:
        cmd = ("Get-CimInstance Win32_Process | Where-Object {$_.Name -eq 'pythonw.exe' "
               "-and $_.CommandLine -match 'dgtf_app[\\\\/]server.py'} | "
               "ForEach-Object { $_.ProcessId }")
        r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                           capture_output=True, text=True, timeout=15, encoding="utf-8", errors="replace")
        return [int(x) for x in (r.stdout or "").split() if x.strip().isdigit()]
    except Exception:
        return []


def _kill_stale() -> list:
    killed = []
    for pid in _stale_pids():
        if pid == os.getpid():
            continue
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                           capture_output=True, timeout=10)
            killed.append(pid)
        except Exception:
            pass
    return killed


def _read_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def _live_tasks(max_age_s: float = 300.0) -> list:
    """Recent live traces = engine still has work; do not kill the control plane."""
    out = []
    try:
        base = ROOT / "outputs"
        now = time.time()
        for jp in base.glob("*.run.json"):
            try:
                if now - jp.stat().st_mtime > max_age_s:
                    continue
                meta = json.loads(jp.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                continue
            if not isinstance(meta, dict) or not meta.get("live"):
                continue
            if str(meta.get("status") or "") in ("running", "queued"):
                out.append(str(meta.get("id") or jp.name)) 
    except Exception:
        pass
    return out


def ensure_online(wait_s: int = 45) -> dict:
    h = health()
    if h.get("ok"):
        out = {"ok": True, "action": "none", "health": h.get("health"),
               "fail_streak": 0, "live_tasks": []}
        _write_state({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **out})
        return out
    _state = _read_state()
    _streak = int(_state.get("fail_streak") or 0) + 1
    _live = _live_tasks()
    if _live:
        # 有引擎正在跑：health 失败优先视为控制面被任务负载压住，不杀。
        out = {"ok": False, "action": "wait_live_task", "fail_streak": _streak,
               "live_tasks": _live[:5], "error": h.get("error")}
        _write_state({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **out})
        return out
    if _streak < 3:
        # 单次 health 失败不重启：App 重 CPU/GIL 时可能只是短暂卡顿。
        out = {"ok": False, "action": "degraded_wait", "fail_streak": _streak,
               "error": h.get("error")}
        _write_state({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **out})
        return out
    killed = _kill_stale()
    p = subprocess.Popen([PYTHONW, "dgtf_app/server.py", "--port", "8765"], cwd=str(ROOT),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    deadline = time.time() + max(10, int(wait_s))
    while time.time() < deadline:
        time.sleep(3)
        h = health()
        if h.get("ok"):
            out = {"ok": True, "action": "restarted", "pid": p.pid,
                   "killed_stale": killed, "health": h.get("health"),
                   "fail_streak": 0}
            _write_state({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **out})
            return out
    out = {"ok": False, "action": "restart_failed", "pid": p.pid,
           "fail_streak": _streak, "error": h.get("error")}
    _write_state({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **out})
    return out


def status() -> dict:
    h = health()
    return {"ok": bool(h.get("ok")), "online": bool(h.get("ok")),
            "health": h.get("health"), "error": h.get("error"),
            "state_path": str(STATE)}


if __name__ == "__main__":
    import sys
    interval = 60
    if "--interval" in sys.argv:
        interval = max(10, int(sys.argv[sys.argv.index("--interval") + 1]))
    print(json.dumps(ensure_online(), ensure_ascii=False))
    while "--watch" in sys.argv:
        time.sleep(interval)
        r = ensure_online()
        if r.get("action") == "restarted":
            print(json.dumps(r, ensure_ascii=False), flush=True)
