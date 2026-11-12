# -*- coding: utf-8 -*-
"""验收单飞锁 + App 稳定门。

目的：
- 同一时刻只允许一个验收/检查套件运行，避免并发套件互相改写
  dgtf_memory/agent_console/super_agent_unified_control.json 与重启 App；
- 验收开始前等待 App 健康且 DSH 探测连续稳定，避开 App 重启竞态窗口。

用法（只应由顶层套件调用，子用例不要加锁，否则会被自己跳过）：
    import _acceptance_gate as gate
    lock = gate.acquire(wait_s=0, tag="run_super_agent_acceptance")
    if not lock.get("ok"):
        gate.skip_exit("acceptance_busy")
    gate.acquire_ready_or_exit(180)   # 或自行调用 wait_app_ready
    ...
    gate.release()
"""
from __future__ import annotations

import json
import os
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK_DIR = ROOT / "runs" / ".locks"
LOCK_PATH = LOCK_DIR / "super_agent_acceptance.lock"
_STATE = {"fh": None, "held": False, "tag": ""}


def _try_lock(fh) -> bool:
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except Exception:
        return False


def _read_holder() -> dict:
    try:
        return json.loads(LOCK_PATH.read_text(encoding="utf-8") or "{}")
    except Exception:
        return {}


def acquire(wait_s: float = 0.0, tag: str = "", poll_s: float = 2.0) -> dict:
    LOCK_DIR.mkdir(parents=True, exist_ok=True)
    fh = LOCK_PATH.open("a+", encoding="utf-8")
    try:
        fh.seek(0, os.SEEK_END)
        if fh.tell() == 0:
            fh.write(" ")
            fh.flush()
    except Exception:
        pass
    end = time.time() + max(0.0, float(wait_s))
    while True:
        if _try_lock(fh):
            _STATE.update(fh=fh, held=True, tag=tag)
            try:
                fh.seek(0)
                fh.truncate()
                fh.write(json.dumps({"pid": os.getpid(), "tag": tag,
                                     "at": round(time.time(), 3)},
                                    ensure_ascii=False))
                fh.flush()
            except Exception:
                pass
            return {"ok": True, "pid": os.getpid(), "tag": tag,
                    "lock": str(LOCK_PATH)}
        if time.time() >= end:
            holder = _read_holder()
            try:
                fh.close()
            except Exception:
                pass
            return {"ok": False, "busy": True, "holder": holder,
                    "lock": str(LOCK_PATH)}
        time.sleep(poll_s)


def release() -> None:
    fh = _STATE.get("fh")
    if not fh:
        return
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    except Exception:
        pass
    try:
        fh.close()
    except Exception:
        pass
    _STATE.update(fh=None, held=False, tag="")


def skip_exit(reason: str, code: int = 3) -> None:
    print(json.dumps({"ok": False, "skipped": reason,
                      "gate": "acceptance", "lock": str(LOCK_PATH)},
                     ensure_ascii=False))
    raise SystemExit(code)


def _token() -> str:
    return (ROOT / "dgtf_memory" / ".access_token").read_text().strip()


def health_once(timeout: float = 8.0):
    try:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(
                "https://127.0.0.1:8765/api/health?t=" + _token(),
                context=ctx, timeout=timeout) as r:
            if r.status != 200:
                return None
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def wait_app_ready(timeout_s: float = 180.0, stable_samples: int = 3,
                   interval_s: float = 3.0) -> dict:
    end = time.time() + max(10.0, float(timeout_s))
    good = 0
    last = None
    while time.time() < end:
        h = health_once()
        dsh = (h or {}).get("dsh") or {}
        ok = bool(h and h.get("ok") and dsh.get("ok"))
        if ok:
            good += 1
            last = h
            if good >= max(1, int(stable_samples)):
                rpc = dsh.get("rpc") or {}
                return {"ok": True, "samples": good,
                        "dsh_rpc_ms": rpc.get("ms"), "interval_s": interval_s}
        else:
            good = 0
        time.sleep(interval_s)
    return {"ok": False, "samples": good,
            "last_health_ok": bool((last or {}).get("ok"))}


def acquire_ready_or_exit(timeout_s: float = 180.0) -> dict:
    ready = wait_app_ready(timeout_s)
    if not ready.get("ok"):
        print(json.dumps({"ok": False, "error": "app_not_ready",
                          "detail": ready, "gate": "acceptance"},
                         ensure_ascii=False))
        release()
        raise SystemExit(2)
    return ready
