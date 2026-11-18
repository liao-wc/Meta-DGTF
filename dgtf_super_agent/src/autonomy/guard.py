# -*- coding: utf-8 -*-
"""Outer autonomy supervisor for the 11-layer runtime and the App.

The autonomy loop is not only a goal runner: it owns the health of the
architecture it drives.  This guard:
- watches the latest 11-layer runs (sensors.architecture);
- watches App /api/health (sensors.app);
- restarts the App headless when it is down and the cooldown allows;
- leaves 11-layer repair as explicit goals for the policy/runner, never does
  silent code edits from the guard.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path


def _state_path(root: Path) -> Path:
    return root / "dgtf_memory" / "autonomy" / "guard.json"


def _load_state(root: Path) -> dict:
    try:
        return json.loads(_state_path(root).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(root: Path, st: dict) -> None:
    p = _state_path(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(st, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    except Exception:
        pass


def _pythonw() -> str:
    exe = Path(sys.executable)
    for cand in (exe.with_name("pythonw.exe"), exe):
        if cand.is_file():
            return str(cand)
    return str(exe)


def _default_launcher(root: Path) -> dict:
    server = root / "dgtf_app" / "server.py"
    if not server.is_file():
        return {"ok": False, "error": "server.py_missing"}
    cmd = [_pythonw(), str(server), "--port", "8765"]
    try:
        p = subprocess.Popen(
            cmd, cwd=str(root), stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                  str(exc)[:200])}




def _dsh_exe():
    import os as _os
    cands = [_os.getenv("DGTF_DSH_EXE", "")]
    local = _os.getenv("LOCALAPPDATA", "")
    if local:
        cands += [str(Path(local) / "Programs" / "DeepSeek Harness"
                       / "DeepSeek Harness.exe"),
                  str(Path(local) / "DeepSeek Harness"
                       / "DeepSeek Harness.exe")]
    for c in cands:
        if c and Path(c).is_file():
            return str(c)
    return ""


def _dsh_process_running() -> bool:
    try:
        r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "DeepSeek Harness.exe" in (r.stdout or "")
    except Exception:
        return False


def _default_dsh_launcher(root: Path) -> dict:
    if _dsh_process_running():
        return {"ok": False, "reason": "gui_running"}
    exe = _dsh_exe()
    if not exe:
        return {"ok": False, "reason": "dsh_exe_not_found"}
    try:
        p = subprocess.Popen([exe], cwd=str(root),
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL,
                             creationflags=getattr(subprocess,
                                                   "CREATE_NO_WINDOW", 0))
        return {"ok": True, "pid": int(getattr(p, "pid", 0) or 0)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}


def supervise(root=".", sensors: dict = None, launcher=None,
              cooldown_s: float = 300.0, repair_enabled=None,
              dsh_launcher=None) -> dict:
    """Observe 11 layers + App; repair only the safe, reversible part."""
    r = Path(root).resolve()
    s = dict(sensors or {})
    now = time.time()
    st = _load_state(r)
    actions = []
    app = dict(s.get("app") or {})
    app_down = (app.get("ok") is False)
    if repair_enabled is None:
        repair_enabled = os.getenv("DGTF_AUTONOMY_APP_REPAIR", "1") not in (
            "0", "false", "off", "no")
    last = float(st.get("last_app_restart") or 0)
    if app_down and repair_enabled and (now - last) >= float(cooldown_s):
        launch = launcher or _default_launcher
        try:
            res = launch(r)
        except Exception as exc:  # noqa: BLE001
            res = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        st["last_app_restart"] = now
        st["last_app_result"] = res
        actions.append({"action": "restart_app", "result": res,
                        "ts": now})
    dsh = dict(s.get("dsh") or {})
    if (repair_enabled and app_down is False and dsh.get("ok") is False
            and (now - float(st.get("last_dsh_restart") or 0)) >= float(cooldown_s)):
        launch_dsh = dsh_launcher or _default_dsh_launcher
        try:
            res_d = launch_dsh(r)
        except Exception as exc:  # noqa: BLE001
            res_d = {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
        st["last_dsh_restart"] = now
        st["last_dsh_result"] = res_d
        actions.append({"action": "restart_dsh", "result": res_d, "ts": now})
    arch = dict(s.get("architecture") or {})
    arch_bad = [a for a in (arch.get("anomalies") or [])
                if str(a.get("kind") or "").startswith("arch_")]
    if arch_bad:
        actions.append({"action": "arch_repair_required",
                        "anomalies": arch_bad[:8], "ts": now})
    st["last_ts"] = now
    st["last_actions"] = actions[-12:]
    st["last_app_ok"] = app.get("ok")
    st["last_dsh_ok"] = dsh.get("ok")
    st["last_arch_ok"] = arch.get("ok")
    _save_state(r, st)
    return {"actions": actions, "state": {
        "app_down": app_down,
        "arch_ok": arch.get("ok"),
        "last_app_restart": st.get("last_app_restart", 0),
        "last_dsh_restart": st.get("last_dsh_restart", 0),
        "dsh_ok": dsh.get("ok"),
        "app_repair_enabled": repair_enabled}}
