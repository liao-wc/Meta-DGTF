#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""进程级 SA autonomy 守护（不依赖 App，不注册 Windows 服务/计划任务）。

设计红线：
- worker 用 DETACHED_PROCESS + CREATE_BREAKAWAY_FROM_JOB 启动，脱离调用它的
  终端/工具 Job；关掉 App、关掉启动它的 shell，worker 仍在推进目标。
- 健康判定按"心跳 + PID"双证据，且 verdict 可拆因（不是笼统 ok=false）：
  no_heartbeat / stale_heartbeat / dead_pid / paused / stopped / running。
- 单实例：文件锁 + PID 存活；重启带指数退避；绝不并发起两个 worker。
- 本脚本自身可 --once 被外部调度，也可 --daemon 前台常驻（它只是看门狗，
  被杀掉后 worker 仍活；再次 --once 会认领同一 worker，不会重复起）。

一切状态落 dgtf_memory/sa_daemon/，都是本地 JSON，零外部依赖。
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

STATE_DIRNAME = "sa_daemon"
HEARTBEAT_TTL_S = 90.0          # 心跳陈旧阈值：worker 每轮 tick 都写
DEFAULT_INTERVAL = 10.0
MAX_BACKOFF_S = 600.0
LOCK_PORT = 8767                # 与 App supervisor(8766) 错开


def paths(root=None):
    base = Path(root).resolve() if root else ROOT
    d = base / "dgtf_memory" / STATE_DIRNAME
    return {
        "base": base,
        "dir": d,
        "heartbeat": d / "heartbeat.json",
        "pid": d / "worker.pid",
        "state": d / "supervisor_state.json",
        "lock": d / "supervisor.lock",
        "out": d / "worker_out.log",
        "err": d / "worker_err.log",
        "stop": d / "STOP",
    }


_detach_sock = None
_lock_fh = None


def acquire_lock(root=None, port=LOCK_PORT):
    """文件锁 + 本地端口双单例；返回 (ok, reason)。判据可注入 port 测冲突。"""
    global _detach_sock, _lock_fh
    p = paths(root)
    try:
        p["dir"].mkdir(parents=True, exist_ok=True)
        fh = p["lock"].open("a+")
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        _lock_fh = fh
    except Exception as exc:  # noqa: BLE001
        return False, "file_lock:" + type(exc).__name__
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if os.name == "nt":
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except Exception:
                pass
        s.bind(("127.0.0.1", int(port)))
        s.listen(1)
        _detach_sock = s
    except Exception as exc:  # noqa: BLE001
        return False, "port_lock:" + type(exc).__name__
    return True, "ok"


def detach_flags():
    """Windows 脱离 Job 的启动标志；非 Windows 返回 0。判据核对每一位。"""
    if os.name != "nt":
        return 0
    return (getattr(subprocess, "DETACHED_PROCESS", 0x8)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
            | 0x01000000)  # CREATE_BREAKAWAY_FROM_JOB


def pid_alive(pid):
    """Windows 下不用 os.kill(pid,0)：子进程可能返回 WinError 87。

    用 OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)+GetExitCodeProcess，
    只读查询，不会误杀，也不受父 Job/句柄权限影响。
    """
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            k32 = ctypes.windll.kernel32
            h = k32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
            if not h:
                return False
            code = ctypes.c_ulong()
            ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
            k32.CloseHandle(h)
            return bool(ok) and int(code.value) == 259  # STILL_ACTIVE
        except Exception:
            pass
    try:
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def read_heartbeat(root=None, now=None, ttl=HEARTBEAT_TTL_S):
    """拆因读心跳。返回 verdict ∈ running/stale_heartbeat/no_heartbeat/bad_heartbeat。"""
    p = paths(root)
    now = float(now if now is not None else time.time())
    f = p["heartbeat"]
    if not f.is_file():
        return {"verdict": "no_heartbeat", "ok": False, "age_s": None}
    try:
        hb = json.loads(f.read_text(encoding="utf-8"))
        ts = float(hb.get("ts"))
    except Exception as exc:  # noqa: BLE001
        return {"verdict": "bad_heartbeat", "ok": False,
                "error": type(exc).__name__}
    age = now - ts
    if age < -5:
        return {"verdict": "bad_heartbeat", "ok": False,
                "error": "future_ts", "age_s": round(age, 1), "hb": hb}
    if age > float(ttl):
        return {"verdict": "stale_heartbeat", "ok": False,
                "age_s": round(age, 1), "hb": hb}
    return {"verdict": "running", "ok": True,
            "age_s": round(age, 1), "hb": hb}


def classify(root=None, now=None, ttl=HEARTBEAT_TTL_S):
    """健康分类：心跳之外还核对 pid 存活 + STOP/PAUSE 标记。"""
    p = paths(root)
    if p["stop"].exists():
        return {"verdict": "stopped", "ok": True, "actionable": False}
    hb = read_heartbeat(root, now=now, ttl=ttl)
    if hb["verdict"] == "no_heartbeat":
        return {"verdict": "no_heartbeat", "ok": False, "actionable": True}
    if hb["verdict"] in ("bad_heartbeat", "stale_heartbeat"):
        return dict(hb, actionable=True)
    pid = (hb.get("hb") or {}).get("pid")
    if pid is None or not pid_alive(pid):
        return {"verdict": "dead_pid", "ok": False, "actionable": True,
                "pid": pid, "hb": hb.get("hb")}
    if (p["dir"] / "PAUSE").exists():
        return {"verdict": "paused", "ok": True, "actionable": False,
                "pid": pid, "hb": hb.get("hb")}
    return {"verdict": "running", "ok": True, "actionable": False,
            "pid": pid, "age_s": hb.get("age_s"), "hb": hb.get("hb")}


def spawn_worker(root=None, interval=DEFAULT_INTERVAL, allow_rollback=True,
                 extra_args=None, popen=None):
    """detached 启动 autonomy daemon --forever；返回 pid。

    popen 可注入，判据据此核对 creationflags/cwd/argv，不必真起进程。
    """
    p = paths(root)
    p["dir"].mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-u", str(ROOT / "scripts" / "autonomy_daemon.py"),
           "--root", str(p["base"]), "--forever",
           "--interval", str(float(interval))]
    if allow_rollback:
        cmd.append("--allow-rollback")
    for x in (extra_args or []):
        cmd.append(str(x))
    flags = 0 if os.name == "nt" else getattr(subprocess, "CREATE_NO_WINDOW", 0)
    flags |= detach_flags()
    runner = popen or subprocess.Popen
    # 注意：父进程在 Popen 后必须关闭这两个句柄——子进程已持有副本。
    # 不关会导致句柄泄漏，且 Windows 上临时目录/日志文件被占用删不掉。
    out = p["out"].open("ab")
    err = p["err"].open("ab")
    try:
        kwargs = {"cwd": str(p["base"]), "stdout": out, "stderr": err,
                  "creationflags": flags}
        try:
            proc = runner(cmd, **kwargs)
        except OSError:
            # 某些 Job 禁止 breakaway：退化为隐藏启动，留痕 in state。
            kwargs["creationflags"] = flags & ~0x01000000
            proc = runner(cmd, **kwargs)
    finally:
        try:
            out.close()
        except Exception:
            pass
        try:
            err.close()
        except Exception:
            pass
    pid = getattr(proc, "pid", 0)
    p["pid"].write_text(str(pid), encoding="utf-8")
    return pid


def load_state(root=None):
    p = paths(root)
    try:
        return json.loads(p["state"].read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def save_state(root=None, **updates):
    p = paths(root)
    st = load_state(root)
    st.update(updates)
    st["ts"] = time.time()
    try:
        tmp = p["state"].with_suffix(".tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(str(tmp), str(p["state"]))
    except Exception:
        pass
    return st


def tick(root=None, now=None, interval=DEFAULT_INTERVAL, ttl=HEARTBEAT_TTL_S,
         allow_rollback=True, popen=None):
    """一次看门狗判定。返回带 verdict + 计数的 dict（0 变化能拆因）。"""
    p = paths(root)
    now = float(now if now is not None else time.time())
    st = load_state(root)
    c = classify(root, now=now, ttl=ttl)
    v = c.get("verdict")

    if p["stop"].exists():
        save_state(root, verdict=v, last_check=now)
        return {"ok": True, "action": "none", "verdict": v,
                "reason": "stop_marker"}
    if c.get("ok") and not c.get("actionable"):
        if st.get("fails") or st.get("next_try_at"):
            save_state(root, verdict=v, fails=0, next_try_at=0,
                       healthy_at=now, last_check=now)
        return {"ok": True, "action": "none", "verdict": v,
                "pid": c.get("pid"), "age_s": c.get("age_s")}

    # 以下都是 actionable：no_heartbeat / stale_heartbeat / bad_heartbeat /
    # dead_pid。先杀掉旧 worker（若 pid 还活但心跳死了），再退避重启。
    old_pid = c.get("pid") or _read_pid(root)
    if old_pid and pid_alive(old_pid) and v in ("stale_heartbeat", "dead_pid"):
        try:
            os.kill(int(old_pid), 9)
        except Exception:
            pass
    next_try = float(st.get("next_try_at") or 0)
    if now < next_try:
        save_state(root, verdict=v, last_check=now)
        return {"ok": False, "action": "backoff", "verdict": v,
                "fails": int(st.get("fails") or 0),
                "next_try_in_s": round(next_try - now, 1)}
    pid = spawn_worker(root, interval=interval,
                       allow_rollback=allow_rollback, popen=popen)
    fails = int(st.get("fails") or 0)
    backoff = 0.0
    # 只有"起了但仍无心跳"才算 fail；正常启动由下轮 classify=running 清零。
    hb2 = read_heartbeat(root, now=now, ttl=ttl)
    if hb2["verdict"] != "running":
        fails += 1
        backoff = min(MAX_BACKOFF_S, 15.0 * (2 ** min(fails - 1, 5)))
    save_state(root, verdict=v, fails=fails,
               next_try_at=now + backoff if backoff else 0,
               last_pid=pid, last_check=now, last_action="spawn")
    return {"ok": bool(pid), "action": "spawn", "verdict": v,
            "pid": pid, "fails": fails, "backoff_s": backoff}


def _read_pid(root=None):
    p = paths(root)
    try:
        return int(p["pid"].read_text(encoding="utf-8").strip())
    except Exception:
        return 0


def status(root=None):
    p = paths(root)
    c = classify(root)
    return {"verdict": c.get("verdict"), "ok": c.get("ok"),
            "pid": c.get("pid") or _read_pid(root),
            "age_s": c.get("age_s"), "ticks": (c.get("hb") or {}).get("ticks"),
            "state": load_state(root)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="one watchdog tick")
    ap.add_argument("--daemon", action="store_true", help="foreground watchdog loop")
    ap.add_argument("--interval", type=float, default=DEFAULT_INTERVAL,
                    help="worker loop interval / watchdog period (s)")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--stop", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--no-rollback", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    p = paths(root)
    p["dir"].mkdir(parents=True, exist_ok=True)

    if a.stop:
        p["stop"].write_text("stop", encoding="utf-8")
        pid = _read_pid(root)
        if pid and pid_alive(pid):
            try:
                os.kill(pid, 9)
            except Exception:
                pass
        print(json.dumps({"ok": True, "action": "stop", "pid": pid},
                         ensure_ascii=False))
        return 0
    if a.resume:
        for name in ("STOP", "PAUSE"):
            try:
                (p["dir"] / name).unlink()
            except Exception:
                pass
        print(json.dumps({"ok": True, "action": "resume"}, ensure_ascii=False))
        return 0
    if a.status:
        print(json.dumps(status(root), ensure_ascii=False, indent=1))
        return 0
    if a.once or a.daemon:
        if a.daemon:
            ok, reason = acquire_lock(root)
            if not ok:
                print(json.dumps({"ok": False, "action": "lock_failed",
                                  "reason": reason}, ensure_ascii=False))
                return 2
        first = tick(root, interval=a.interval,
                     allow_rollback=not a.no_rollback)
        print(json.dumps(first, ensure_ascii=False), flush=True)
        if a.once:
            return 0 if first.get("ok") else 1
        while True:
            time.sleep(max(3.0, float(a.interval)))
            out = tick(root, interval=a.interval,
                       allow_rollback=not a.no_rollback)
            print(json.dumps(out, ensure_ascii=False), flush=True)
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
