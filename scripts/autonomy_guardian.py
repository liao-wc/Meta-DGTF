# -*- coding: utf-8 -*-
"""App 总守护控制面：查看/启动/停止 SA 自主层的 guard-only 常驻守护。

用法：
  python scripts/autonomy_guardian.py --status
  python scripts/autonomy_guardian.py --start
  python scripts/autonomy_guardian.py --stop      # 写 STOP，暂停重启动作
  python scripts/autonomy_guardian.py --resume    # 移除 STOP
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HB = ROOT / "dgtf_memory" / "autonomy" / "guardian_heartbeat.json"
STOP = ROOT / "dgtf_memory" / "autonomy" / "STOP"
LOG = ROOT / "dgtf_memory" / "autonomy_guardian.log"
DAEMON = ROOT / "scripts" / "autonomy_daemon.py"
LEASE_S = 90.0

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        return {}


def _pid_alive(pid) -> bool:
    """跨权限级别检查进程是否存活（Windows 用 OpenProcess，避免 os.kill 的坑）。"""
    try:
        pid = int(pid or 0)
    except Exception:  # noqa: BLE001
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            h = ctypes.windll.kernel32.OpenProcess(
                0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return False
            code = wintypes.DWORD()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(
                h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return bool(ok) and int(code.value) == 259  # STILL_ACTIVE
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except Exception:  # noqa: BLE001
        return False


def _hb_state() -> dict:
    rec = _read(HB)
    try:
        ts = float(rec.get("ts") or 0)
    except Exception:  # noqa: BLE001
        ts = 0.0
    age = (time.time() - ts) if ts else None
    alive = bool(ts and age is not None and age <= LEASE_S
                 and not rec.get("stopped") and _pid_alive(rec.get("pid")))
    return {"heartbeat": rec, "age_s": age, "alive": alive}


def status() -> dict:
    hb = _hb_state()
    guard = {}
    try:
        from dgtf_engine.sa.autonomy.guard import status as _gstatus
        guard = _gstatus(str(ROOT))
    except Exception as exc:  # noqa: BLE001
        guard = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    return {"ok": True, "role": "app_chief_guardian",
            "online": hb["alive"], "heartbeat": hb["heartbeat"],
            "heartbeat_age_s": hb["age_s"], "guard": guard,
            "stopped": STOP.exists(), "daemon": str(DAEMON)}


def start() -> dict:
    if STOP.exists():
        return {"ok": False, "started": False, "reason": "stopped_by_marker",
                "hint": "先 --resume 再 --start"}
    hb = _hb_state()
    if hb["alive"]:
        return {"ok": True, "started": False, "reason": "already_running",
                "pid": hb["heartbeat"].get("pid")}
    if not DAEMON.is_file():
        return {"ok": False, "error": "daemon_missing"}
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    runner = str(pyw) if pyw.is_file() else str(exe)
    flags = 0
    if os.name == "nt":
        flags = (getattr(subprocess, "CREATE_NO_WINDOW", 0)
                 | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                 | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                 | 0x01000000)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    fh = LOG.open("ab")
    cmd = [runner, str(DAEMON), "--guard-only", "--interval", "15",
           "--root", str(ROOT)]
    try:
        try:
            proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                                    stdin=subprocess.DEVNULL,
                                    creationflags=flags)
        except OSError:
            # 某些 Job 禁止 breakaway（WinError 5）：退化为普通隐藏启动。
            proc = subprocess.Popen(
                cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        try:
            fh.close()
        except Exception:  # noqa: BLE001
            pass
    for _ in range(30):
        time.sleep(0.5)
        if _hb_state()["alive"]:
            return {"ok": True, "started": True,
                    "pid": int(getattr(proc, "pid", 0) or 0)}
    return {"ok": False, "started": True, "error": "heartbeat_timeout",
            "pid": int(getattr(proc, "pid", 0) or 0)}


def stop() -> dict:
    STOP.parent.mkdir(parents=True, exist_ok=True)
    STOP.write_text("stop", encoding="utf-8")
    return {"ok": True, "stopped": True, "marker": str(STOP)}


def resume() -> dict:
    try:
        STOP.unlink()
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "stopped": False}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--start", action="store_true")
    ap.add_argument("--stop", action="store_true")
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    if a.start:
        out = start()
    elif a.stop:
        out = stop()
    elif a.resume:
        out = resume()
    else:
        out = status()
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
