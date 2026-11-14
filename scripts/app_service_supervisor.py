# -*- coding: utf-8 -*-
"""App 8765 外部守护：只在服务不可达且端口空闲时拉起，不占用端口。"""
import argparse
import json
import os
import socket
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _token() -> str:
    """每次使用时重读口令文件：其他会话可能轮换 token，缓存旧值会导致 401。"""
    try:
        return (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        return ""


TOKEN = _token()
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8765"
LOG = ROOT / "dgtf_memory" / "app_supervisor.log"
PID_FILE = ROOT / "dgtf_memory" / "app_supervisor.pid"
LOCK_FILE = ROOT / "dgtf_memory" / "app_supervisor.lock"
_LOCK_FH = None


_LOCK_SOCK = None


def _acquire_lock():
    global _LOCK_FH, _LOCK_SOCK
    try:
        fh = LOCK_FILE.open("a+")
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        _LOCK_FH = fh
    except Exception:
        return False
    # 进程级单例：仅一个 supervisor 能绑定本机 8766。
    try:
        import socket as _sock
        s = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
        if os.name == "nt":
            try:
                s.setsockopt(_sock.SOL_SOCKET, _sock.SO_EXCLUSIVEADDRUSE, 1)
            except Exception:
                pass
        s.bind(("127.0.0.1", 8766))
        s.listen(1)
        _LOCK_SOCK = s
    except Exception:
        return False
    return True


def _log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg)
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    print(line)


def _healthy():
    """健康探测：优先 /api/health（快且稳定），失败再退回 /api/ping。

    背景：/api/ping 在负载下可能长时间不返回，导致守护误判“挂死”并杀 App，
    形成重启风暴——这就是 timeline 等验收反复被连接重置的根因。
    """
    for path in ("/api/health", "/api/ping"):
        try:
            with urllib.request.urlopen(BASE + path + "?t=" + _token(),
                                        context=CTX, timeout=15) as r:
                if r.status != 200:
                    continue
                if path == "/api/health":
                    d = json.loads(r.read().decode("utf-8", "replace"))
                    if d.get("ok"):
                        return True
                    continue
                return True
        except Exception:
            continue
    return False


def _kill_unhealthy_app():
    """Kill a hung App only when ping has failed for several ticks."""
    if os.name != "nt":
        return False
    ps = ("Get-CimInstance Win32_Process | "
          "Where-Object { $_.CommandLine -like '*dgtf_app\\server.py*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                        "-Command", ps], capture_output=True, timeout=20,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception:
        return False


def _port_open():
    try:
        with socket.create_connection(("127.0.0.1", 8765), timeout=2):
            return True
    except Exception:
        return False


def _start_app():
    cmd = [sys.executable, "-u", str(ROOT / "dgtf_app" / "server.py"),
           "--port", "8765",
           "--no-agent-daemon", "--local-chain-watchdog", "off"]
    flags = 0
    detach_flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        # 让被守护的 App 脱离当前命令行 Job，避免工具/终端退出时被连带杀死。
        detach_flags = (getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                        | 0x01000000)  # CREATE_BREAKAWAY_FROM_JOB
    try:
        out = (ROOT / "dgtf_memory" / "supervised_app_out.log").open("ab")
        err = (ROOT / "dgtf_memory" / "supervised_app_err.log").open("ab")
    except Exception:
        out, err = subprocess.DEVNULL, subprocess.DEVNULL
    try:
        proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=out, stderr=err,
                                creationflags=flags | detach_flags)
    except OSError:
        # 某些 Job 禁止 breakaway：退化为普通隐藏启动。
        proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=out, stderr=err,
                                creationflags=flags)
    # 高负载下 App 需要优先响应健康检查/API，避免被验收/本地任务拖到超时。
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "(Get-Process -Id %d).PriorityClass='High'" % proc.pid],
            capture_output=True, timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        pass
    return proc.pid


def _pid_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except Exception:
        return False


def _already_running():
    try:
        pid = int(PID_FILE.read_text(encoding="utf-8").strip())
    except Exception:
        return False
    if pid != os.getpid() and _pid_alive(pid):
        return True
    return False


STATE_PATH = ROOT / "dgtf_memory" / "app_supervisor_state.json"


def _state_load():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def _state_save(st):
    try:
        STATE_PATH.write_text(json.dumps(st, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    except Exception:
        pass


def tick():
    st = _state_load()
    now = time.time()
    next_try = float(st.get("next_try_at") or 0)
    if _healthy():
        if st.get("fails") or next_try or st.get("busy_ticks"):
            st.update({"fails": 0, "next_try_at": 0, "healthy_at": now,
                       "busy_ticks": 0})
            _state_save(st)
        return {"ok": True, "action": "none", "reason": "healthy"}
    if _port_open():
        busy = int(st.get("busy_ticks") or 0) + 1
        if busy >= 18:
            _log("port open but ping failed for %d ticks; kill hung App" % busy)
            _kill_unhealthy_app()
            st.update({"busy_ticks": 0, "last_kill_at": now})
            _state_save(st)
            return {"ok": False, "action": "killed_unhealthy",
                    "reason": "port_busy_unhealthy"}
        st["busy_ticks"] = busy
        _state_save(st)
        _log("port 8765 open but ping failed; tick %d/12" % busy)
        return {"ok": False, "action": "none", "reason": "port_busy_unhealthy"}
    if now < next_try:
        _log("backoff: skip start for %ds (fails=%s)"
             % (int(next_try - now), st.get("fails")))
        return {"ok": False, "action": "none", "reason": "backoff",
                "fails": int(st.get("fails") or 0),
                "next_try_in_s": int(next_try - now)}
    pid = _start_app()
    _log("app down; started pid=" + str(pid))
    for _ in range(12):
        time.sleep(1)
        if _healthy():
            _log("app recovered pid=" + str(pid))
            st.update({"fails": 0, "next_try_at": 0, "last_pid": pid,
                       "healthy_at": time.time()})
            _state_save(st)
            return {"ok": True, "action": "started", "pid": pid}
    fails = int(st.get("fails") or 0) + 1
    backoff = min(600, 15 * (2 ** min(fails - 1, 5)))
    st.update({"fails": fails, "next_try_at": time.time() + backoff,
               "last_pid": pid})
    _state_save(st)
    _log("app started but unhealthy (fails=%d); backoff %ds" % (fails, backoff))
    return {"ok": False, "action": "started_unhealthy", "pid": pid,
            "fails": fails, "backoff_s": backoff}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--interval", type=float, default=10.0)
    args = ap.parse_args()
    if not args.once:
        if not _acquire_lock():
            print("another supervisor is running")
            return
        try:
            PID_FILE.write_text(str(os.getpid()), encoding="utf-8")
        except Exception:
            pass
    while True:
        try:
            out = tick()
        except Exception as exc:  # noqa: BLE001
            out = {"ok": False, "error": str(exc)[:200]}
        print(json.dumps(out, ensure_ascii=False), flush=True)
        if args.once:
            raise SystemExit(0 if out.get("ok") else 1)
        time.sleep(max(3.0, float(args.interval)))


if __name__ == "__main__":
    main()
