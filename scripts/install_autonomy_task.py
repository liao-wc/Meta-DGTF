#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install the autonomy worker as a Windows logon scheduled task.

The task runs pythonw.exe (headless) with --forever, so it survives App exit
and reboot, without a visible console window.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASK = "DGTF-SuperAgent-Autonomy"


def pythonw() -> str:
    exe = Path(sys.executable)
    for cand in (exe.with_name("pythonw.exe"), exe):
        if cand.is_file():
            return str(cand)
    return str(exe)


def _run(args):
    r = subprocess.run(args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace",
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return {"ok": r.returncode == 0,
            "code": r.returncode,
            "out": ((r.stdout or "") + "\n" + (r.stderr or ""))[-3000:]}


def startup_dir() -> Path:
    appdata = os.getenv("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return (Path(appdata) / "Microsoft" / "Windows" / "Start Menu"
            / "Programs" / "Startup")


def startup_file() -> Path:
    return startup_dir() / (TASK + ".vbs")


def install_startup() -> dict:
    daemon = ROOT / "scripts" / "autonomy_daemon.py"
    startup_dir().mkdir(parents=True, exist_ok=True)
    _nl = chr(13) + chr(10)
    vbs = ('Set ws = CreateObject("WScript.Shell")' + _nl
           + 'ws.Run Chr(34) & "' + pythonw() + '" & Chr(34) & " " & '
           + 'Chr(34) & "' + str(daemon) + '" & Chr(34) & " --root " & '
           + 'Chr(34) & "' + str(ROOT) + '" & Chr(34) & " --forever '
           + '--interval 60", 0, False' + _nl)
    startup_file().write_text(vbs, encoding="utf-16")
    return {"ok": startup_file().is_file(), "path": str(startup_file())}


def query() -> dict:
    r = _run(["schtasks", "/Query", "/TN", TASK, "/FO", "LIST"])
    r["startup"] = {"ok": startup_file().is_file(),
                    "path": str(startup_file())}
    r["ok"] = bool(r.get("ok") or r["startup"]["ok"])
    return r


def install() -> dict:
    daemon = ROOT / "scripts" / "autonomy_daemon.py"
    cmd = '"%s" "%s" --root "%s" --forever --interval 60' % (
        pythonw(), daemon, ROOT)
    return _run(["schtasks", "/Create", "/SC", "ONLOGON", "/TN", TASK,
                 "/TR", cmd, "/RL", "LIMITED", "/F"])


def uninstall() -> dict:
    return _run(["schtasks", "/Delete", "/TN", TASK, "/F"])


def start() -> dict:
    return _run(["schtasks", "/Run", "/TN", TASK])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--start", action="store_true")
    ap.add_argument("--query", action="store_true")
    a = ap.parse_args()
    out = {}
    if a.install:
        out["install"] = install()
        if not out["install"].get("ok"):
            out["startup_fallback"] = install_startup()
    if a.uninstall:
        out["uninstall"] = uninstall()
        try:
            startup_file().unlink(missing_ok=True)
            out["startup_removed"] = True
        except Exception:
            pass
    if a.start:
        out["start"] = start()
    out["query"] = query()
    print(out["query"].get("out", "")[-2000:])
    return 0 if out["query"].get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
