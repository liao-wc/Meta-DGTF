# -*- coding: utf-8 -*-
"""App 内建 Meta-DGTF 混合链 watchdog 守护（无头，2026-11-28）。

背景：
  hybrid_chain_watchdog.py 负责 8080/8081/8774 的探活与拉起；它本身
  需要一个常驻父进程。WMI 启动能脱离会话，但重启机器/被清理后不会自愈。
  App 进程启动时确保 watchdog 在线，并每 60s 复查一次 —— 只要 App 在，
  混合链的守护就不会静默消失。

红线：
  1. 只在 hybrid 模式动作；legacy 下零副作用（测试/脚本默认 legacy）。
  2. 只拉起 watchdog，不直接拉起/杀 8080/8081/8774；职责边界不混。
  3. 只读状态文件判断心跳；不占端口、不写历史、不写 outputs。
  4. 拉起用 pythonw + DETACHED_PROCESS + CREATE_BREAKAWAY_FROM_JOB，
     无控制台窗口，避免 Ctrl+C / 终端退出连带打断。
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WATCHDOG_SCRIPT = ROOT / "scripts" / "hybrid_chain_watchdog.py"
STATE = ROOT / "dgtf_memory" / "hybrid_chain_watchdog_state.json"
LOG = ROOT / "dgtf_memory" / "hybrid_chain_supervisor.log"
SPAWN_LOG = ROOT / "dgtf_memory" / "sa_chain_watchdog_spawn.log"
STALE_S = 90.0
COOLDOWN_S = 30.0
_INTERVAL = 60.0

_LOCK = threading.Lock()
_LAST_SPAWN = 0.0
_THREAD: threading.Thread | None = None


def _flag(name: str, default: str = "0") -> bool:
    return str(os.getenv(name, default)).strip().lower() not in (
        "0", "false", "off", "no", "")


def _state_path() -> Path:
    return Path(os.getenv("DGTF_SA_WATCHDOG_STATE")
                or os.getenv("DGTF_WB_WATCHDOG_STATE")
                or str(STATE))


def state_age(now: float | None = None) -> float | None:
    """watchdog 状态文件的最近写入年龄（秒）；读不到返回 None。"""
    try:
        st = _state_path().stat()
        return max(0.0, (time.time() if now is None else float(now))
                   - st.st_mtime)
    except Exception:
        return None


def _log(msg: str) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg)
    try:
        path = Path(os.getenv("DGTF_SA_SUPERVISOR_LOG")
                    or os.getenv("DGTF_WB_SUPERVISOR_LOG")
                    or str(LOG))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _hybrid() -> bool:
    try:
        try:
            import hybrid_chain as hc
        except Exception:  # noqa: BLE001
            from dgtf_app import hybrid_chain as hc
        return hc.mode() == "hybrid"
    except Exception:
        return False


def _watchdog_cmd() -> list:
    exe = Path(sys.executable)
    if exe.name.lower() == "python.exe":
        pyw = exe.with_name("pythonw.exe")
        if pyw.is_file():
            exe = pyw
    return [str(exe), str(WATCHDOG_SCRIPT), "--interval", "20"]


def ensure(force: bool = False, now: float | None = None,
           spawn_fn=None, age_fn=None) -> dict:
    """确保 watchdog 在线；返回可审计动作（不抛异常）。"""
    global _LAST_SPAWN
    now = time.time() if now is None else float(now)
    if not _hybrid():
        return {"ok": False, "action": "skipped", "reason": "legacy"}
    age = age_fn(now) if age_fn else state_age(now)
    if age is not None and age <= STALE_S:
        return {"ok": True, "action": "already_running",
                "state_age_s": round(age, 1)}
    if not force and (now - float(_LAST_SPAWN or 0)) < COOLDOWN_S:
        return {"ok": False, "action": "cooldown",
                "next_in_s": round(COOLDOWN_S - (now - _LAST_SPAWN), 1)}
    cmd = _watchdog_cmd()
    if not WATCHDOG_SCRIPT.is_file():
        return {"ok": False, "action": "spawn_failed",
                "error": "watchdog script missing"}
    try:
        if spawn_fn is not None:
            proc = spawn_fn(cmd)
        else:
            fh = SPAWN_LOG.open("ab")
            flags = 0
            if os.name == "nt":
                flags = (getattr(subprocess, "CREATE_NO_WINDOW", 0)
                         | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                         | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                         | 0x01000000)  # CREATE_BREAKAWAY_FROM_JOB
            try:
                proc = subprocess.Popen(
                    cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                    stdin=subprocess.DEVNULL, creationflags=flags)
            except OSError:
                proc = subprocess.Popen(
                    cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                    stdin=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            finally:
                try:
                    fh.close()
                except Exception:
                    pass
        pid = int(getattr(proc, "pid", 0) or 0)
        _LAST_SPAWN = now
        _log("spawned watchdog pid=%s cmd=%s" % (pid, " ".join(cmd)))
        return {"ok": True, "action": "spawned", "pid": pid,
                "cmd": cmd, "state_age_s": (round(age, 1)
                                            if age is not None else None)}
    except Exception as exc:  # noqa: BLE001
        _log("spawn failed: %s: %s" % (type(exc).__name__, exc))
        return {"ok": False, "action": "spawn_failed",
                "error": type(exc).__name__ + ": " + str(exc)[:200]}


def start_thread(interval: float = _INTERVAL) -> dict:
    """App 启动时调用；hybrid 下起 daemon 线程，legacy 直接跳过。"""
    global _THREAD, _INTERVAL
    if not _hybrid():
        return {"ok": False, "action": "skipped", "reason": "legacy"}
    with _LOCK:
        if _THREAD is not None and _THREAD.is_alive():
            return {"ok": True, "action": "already_started"}
        _INTERVAL = max(15.0, float(interval or _INTERVAL))

        def _loop():
            while True:
                try:
                    out = ensure()
                    if out.get("action") not in ("already_running", "cooldown"):
                        _log("ensure: " + str(out))
                except Exception as exc:  # noqa: BLE001
                    _log("loop error: %s: %s" % (type(exc).__name__, exc))
                time.sleep(_INTERVAL)

        t = threading.Thread(target=_loop, daemon=True,
                             name="sa-chain-supervisor")
        _THREAD = t
        t.start()
        _log("thread started interval=%ss pid=%s" % (_INTERVAL, os.getpid()))
        return {"ok": True, "action": "started", "interval_s": _INTERVAL}


if __name__ == "__main__":
    print(ensure(force=True))
