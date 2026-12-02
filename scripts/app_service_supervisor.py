# -*- coding: utf-8 -*-
"""App 8765 外部守护：只在服务不可达且端口空闲时拉起，不占用端口。"""
import argparse
import hashlib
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

# ★ 2026-12-02：「守护加载的是旧代码」是真实事故（12-01 加进守护的语法预检，
#   运行中的旧进程从未加载，两天里仍照常拉起出错的 server.py）。
#   这里在启动时把「本进程加载到的脚本指纹」落盘，配合
#   scripts/check_supervisor_fresh.py 进 fast_gate，能直接判出「跑了旧代码」。
SUPERVISOR_FILE = Path(__file__).resolve()
BUILD_FILE = ROOT / "dgtf_memory" / "app_supervisor_build.json"
SYNTAX_MARK = ROOT / "dgtf_memory" / "server_syntax_error.json"
_STARTED_AT = time.time()


def _build_id(path=None) -> str:
    try:
        return hashlib.sha256(Path(path or SUPERVISOR_FILE).read_bytes()).hexdigest()[:12]
    except Exception:  # noqa: BLE001
        return ""


_RUNNING_BUILD = _build_id()


def _publish_build():
    """把「运行中的守护指纹」写盘，供门禁判断是否加载了最新实现。"""
    rec = {"pid": os.getpid(),
           "started_at": _STARTED_AT,
           "started_at_iso": time.strftime("%Y-%m-%dT%H:%M:%S",
                                          time.localtime(_STARTED_AT)),
           "build": _RUNNING_BUILD,
           "file": SUPERVISOR_FILE.relative_to(ROOT).as_posix(),
           "ts": time.time()}
    try:
        BUILD_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = BUILD_FILE.with_name(BUILD_FILE.name + ".tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(BUILD_FILE)
    except Exception:  # noqa: BLE001
        pass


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


# ── App 总守护（SA 自主层 guard-only daemon） ─────────────────────
CHIEF_HB = ROOT / "dgtf_memory" / "autonomy" / "guardian_heartbeat.json"
CHIEF_LEASE_S = 90.0


def _chief_state():
    try:
        return json.loads(CHIEF_HB.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def _chief_alive():
    rec = _chief_state()
    if rec.get("stopped"):
        return False
    try:
        ts = float(rec.get("ts") or 0)
    except Exception:
        return False
    if not ts or (time.time() - ts) > CHIEF_LEASE_S:
        return False
    pid = int(rec.get("pid") or 0)
    return pid > 0 and _pid_alive(pid)


def _ensure_chief(st):
    """总守护不在线时拉起它；App 重启由它优先负责。"""
    if os.environ.get("DGTF_AUTONOMY_CHIEF", "1").strip().lower() in (
            "0", "false", "off", "no"):
        return False
    if (ROOT / "dgtf_memory" / "autonomy" / "STOP").exists():
        return False  # 用户显式停止自主层：不再拉起总守护
    if _chief_alive():
        return False
    now = time.time()
    if now - float(st.get("chief_spawn_at") or 0) < 60:
        return False
    daemon = ROOT / "scripts" / "autonomy_daemon.py"
    if not daemon.is_file():
        return False
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    runner = str(pyw) if pyw.is_file() else str(exe)
    logf = ROOT / "dgtf_memory" / "autonomy_guardian.log"
    try:
        logf.parent.mkdir(parents=True, exist_ok=True)
        fh = logf.open("ab")
    except Exception:
        fh = subprocess.DEVNULL
    flags = 0
    if os.name == "nt":
        flags = (getattr(subprocess, "CREATE_NO_WINDOW", 0)
                 | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                 | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                 | 0x01000000)  # CREATE_BREAKAWAY_FROM_JOB
    cmd = [runner, str(daemon), "--guard-only", "--interval", "15",
           "--root", str(ROOT)]
    try:
        try:
            proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                                    stdin=subprocess.DEVNULL,
                                    creationflags=flags)
        except OSError:
            proc = subprocess.Popen(
                cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        st["chief_spawn_at"] = now
        st["chief_pid"] = int(getattr(proc, "pid", 0) or 0)
        _state_save(st)
        _log("autonomy chief guardian started pid=%s" % st["chief_pid"])
        return True
    except Exception as exc:  # noqa: BLE001
        _log("autonomy chief spawn failed: %s: %s"
             % (type(exc).__name__, str(exc)[:200]))
        return False
    finally:
        try:
            if fh is not subprocess.DEVNULL:
                fh.close()
        except Exception:  # noqa: BLE001
            pass


def _syntax_ok(path=None):
    """拉起前先做语法体检。

    ★ 2026-12-02 巡检修复：并发编辑期间 server.py 会瞬时语法错误（实测
    chief_app_err.log 出现 `IndentationError: unexpected indent`）。旧实现照常
    spawn，结果秒崩 + 错误日志刷屏 + 进入退避循环，把「正在编辑」误判成
    「服务坏了」。这里在启动前编译一次：不通过就本轮跳过、60s 后再试。
    返回 (ok, 错误摘要)。path 仅用于自测。
    """
    src = Path(path) if path else (ROOT / "dgtf_app" / "server.py")
    try:
        import py_compile
        py_compile.compile(str(src), doraise=True)
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, ("%s: %s" % (type(exc).__name__, exc))[:200]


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


def _long_task_active():
    """有进度持续更新的长任务时，健康探测失败先不杀 App。"""
    d = ROOT / "dgtf_memory" / "long_tasks" / "progress"
    try:
        files = list(d.glob("*.json"))
    except Exception:
        return False
    now = time.time()
    for f in files:
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if rec.get("status") != "running":
            continue
        try:
            age = now - float(rec.get("updated") or 0)
        except Exception:
            continue
        if age < 180:
            return True
    return False




# ── App 自发布守护（release/restart/health/rollback） ──────────────
RELEASE_HB = ROOT / "dgtf_memory" / "autonomy" / "release_guard_heartbeat.json"
RELEASE_LEASE_S = 150.0


def _release_guard_alive():
    try:
        rec = json.loads(RELEASE_HB.read_text(encoding="utf-8")) or {}
    except Exception:
        return False
    try:
        ts = float(rec.get("ts") or 0)
    except Exception:
        return False
    if not ts or (time.time() - ts) > RELEASE_LEASE_S:
        return False
    pid = int(rec.get("pid") or 0)
    return pid > 0 and _pid_alive(pid)


def _ensure_release_guard(st):
    if os.environ.get("DGTF_SELF_RELEASE", "1").strip().lower() in (
            "0", "false", "off", "no"):
        return False
    if (ROOT / "dgtf_memory" / "autonomy" / "STOP").exists():
        return False
    if _release_guard_alive():
        return False
    now = time.time()
    if now - float(st.get("release_guard_spawn_at") or 0) < 60:
        return False
    daemon = ROOT / "scripts" / "app_self_release_guard.py"
    if not daemon.is_file():
        return False
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    runner = str(pyw) if pyw.is_file() else str(exe)
    logf = ROOT / "dgtf_memory" / "self_release.log"
    try:
        logf.parent.mkdir(parents=True, exist_ok=True)
        fh = logf.open("ab")
    except Exception:
        fh = subprocess.DEVNULL
    flags = 0
    if os.name == "nt":
        flags = (getattr(subprocess, "CREATE_NO_WINDOW", 0)
                 | getattr(subprocess, "DETACHED_PROCESS", 0x8)
                 | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
                 | 0x01000000)
    cmd = [runner, str(daemon), "--interval", "60", "--root", str(ROOT)]
    try:
        try:
            proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                                    stdin=subprocess.DEVNULL,
                                    creationflags=flags)
        except OSError:
            proc = subprocess.Popen(
                cmd, cwd=str(ROOT), stdout=fh, stderr=fh,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        st["release_guard_spawn_at"] = now
        st["release_guard_pid"] = int(getattr(proc, "pid", 0) or 0)
        _state_save(st)
        _log("self-release guard started pid=%s" % st["release_guard_pid"])
        return True
    except Exception as exc:  # noqa: BLE001
        _log("self-release guard spawn failed: %s: %s"
             % (type(exc).__name__, str(exc)[:200]))
        return False
    finally:
        try:
            if fh is not subprocess.DEVNULL:
                fh.close()
        except Exception:
            pass



def tick():
    st = _state_load()
    now = time.time()
    next_try = float(st.get("next_try_at") or 0)
    _ensure_chief(st)
    _ensure_release_guard(st)
    if _healthy():
        if (st.get("fails") or next_try or st.get("busy_ticks")
                or st.get("chief_defer_since")):
            st.update({"fails": 0, "next_try_at": 0, "healthy_at": now,
                       "busy_ticks": 0, "chief_defer_since": 0})
            _state_save(st)
        return {"ok": True, "action": "none", "reason": "healthy"}
    chief = _chief_alive()
    port_open = _port_open()
    if not port_open and chief:
        defer_since = float(st.get("chief_defer_since") or 0)
        if not defer_since:
            st["chief_defer_since"] = now
            _state_save(st)
            _log("app down; autonomy chief online -> defer restart")
            return {"ok": False, "action": "defer_chief",
                    "reason": "chief_online"}
        if (now - defer_since) < 90:
            return {"ok": False, "action": "defer_chief",
                    "reason": "chief_online",
                    "defer_s": int(now - defer_since)}
        _log("autonomy chief online but app still down after %ds; "
             "supervisor fallback" % int(now - defer_since))
    st["chief_defer_since"] = 0
    if _long_task_active():
        _log("health fail but long task active -> defer kill")
        return {"ok": False, "action": "defer_long_task",
                "reason": "long_task_active"}
    if port_open:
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
    _ok, _err = _syntax_ok()
    if not _ok:
        _log("skip start: server.py 语法检查未通过（可能正在被编辑）：" + _err)
        # 落一个可见标记：运维/巡检能立刻看到「App 起不来是因为源码正在被改」，
        # 而不是把它当成服务故障反复排查。
        try:
            SYNTAX_MARK.write_text(json.dumps(
                {"ts": time.time(),
                 "ts_iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "error": _err,
                 "file": "dgtf_app/server.py"}, ensure_ascii=False, indent=1),
                encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        st["next_try_at"] = now + 60
        _state_save(st)
        return {"ok": False, "action": "none", "reason": "syntax_error",
                "error": _err}
    try:
        if SYNTAX_MARK.exists():
            SYNTAX_MARK.unlink()
    except Exception:  # noqa: BLE001
        pass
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
    _publish_build()
    while True:
        try:
            _publish_build()
            out = tick()
        except Exception as exc:  # noqa: BLE001
            out = {"ok": False, "error": str(exc)[:200]}
        print(json.dumps(out, ensure_ascii=False), flush=True)
        if args.once:
            raise SystemExit(0 if out.get("ok") else 1)
        time.sleep(max(3.0, float(args.interval)))


if __name__ == "__main__":
    main()
