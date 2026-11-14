#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the complete Super Agent acceptance suite and summarize results."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROGRESS = ROOT / "dgtf_memory" / "full_check_progress.jsonl"
SCRIPTS = [
    ("ui_contract", "super_agent_ui_contract_check.py", 300),
    ("router", "super_agent_router_check.py", 240),
    ("coordinator", "super_agent_coordinator_check.py", 240),
    ("session_permissions", "super_agent_session_permissions_check.py", 240),
    ("llm_key", "super_agent_llm_key_check.py", 180),
    ("runtime", "super_agent_runtime_check.py", 300),
    ("browser", "super_agent_browser_check.py", 300),
    ("gui_auth", "super_agent_gui_auth_check.py", 180),
    ("dsh_recovery", "super_agent_dsh_recovery_check.py", 180),
    ("local_run", "super_agent_local_run_check.py", 1200),
    ("no_queue", "super_agent_no_queue_check.py", 480),
    ("main_no_queue", "super_agent_main_no_queue_check.py", 180),
    ("send_idempotency", "super_agent_send_idempotency_check.py", 180),
    ("goal_scope", "super_agent_goal_scope_check.py", 180),
    ("worktree", "super_agent_worktree_check.py", 900),
    ("v2", "super_agent_v2_check.py", 600),
    ("team", "super_agent_team_check.py", 900),
    ("team_unify", "super_agent_team_unify_check.py", 180),
    ("team_sources", "super_agent_team_sources_check.py", 180),
    ("team_aggregation", "super_agent_team_aggregation_check.py", 1800),
    ("source_webhook", "super_agent_source_check.py", 180),
    ("outbox_webhook", "super_agent_outbox_webhook_check.py", 240),
    ("outbox_preflight", "super_agent_outbox_preflight_check.py", 180),
    ("github_outbound", "super_agent_github_outbound_check.py", 240),
    ("feishu_outbound", "super_agent_feishu_outbound_check.py", 240),
    ("outbox_credentials", "super_agent_outbox_credentials_check.py", 120),
    ("experience", "super_agent_experience_check.py", 120),
    ("outbox_configure", "super_agent_outbox_configure_check.py", 120),
    ("async_recovery", "super_agent_async_recovery_check.py", 120),
    ("experience_api", "super_agent_experience_api_check.py", 120),
    ("experience_feedback", "super_agent_experience_feedback_check.py", 120),
    ("audit_retention", "super_agent_audit_retention_check.py", 120),
    ("cadf_pruning", "super_agent_context_pruning_check.py", 120),
    ("cadf_blind_ui", "super_agent_cadf_blind_ui_check.py", 180),
]


def _app_ready(timeout=120):
    import ssl
    import urllib.request
    token = ""
    try:
        token = (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        return False
    ctx = ssl._create_unverified_context()
    end = time.time() + max(1, timeout)
    while time.time() < end:
        try:
            with urllib.request.urlopen(
                    "https://127.0.0.1:8765/api/ping?t=" + token,
                    context=ctx, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
            if data.get("ok"):
                try:
                    with urllib.request.urlopen(
                            "https://127.0.0.1:8765/api/super_agent/health?t="
                            + token, context=ctx, timeout=30) as resp:
                        resp.read()
                except Exception:
                    pass
                try:
                    with urllib.request.urlopen(
                            "https://127.0.0.1:8765/api/super_agent/unified/status?t="
                            + token, context=ctx, timeout=30) as resp:
                        resp.read()
                except Exception:
                    pass
                return True
        except Exception:
            pass
        time.sleep(2)
    return False


def _run_script(path, timeout):
    """Run one suite fully detached with file-redirected stdio.

    Pipes/console handles were associated with 0xC000013A kills under the
    DSH job; detached + file output avoids that class of interruption.
    """
    import types as _types
    _flags = 0
    if os.name == "nt":
        _flags = (getattr(subprocess, "CREATE_NO_WINDOW", 0)
                  | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                  | getattr(subprocess, "DETACHED_PROCESS", 0)
                  | 0x01000000)  # CREATE_BREAKAWAY_FROM_JOB
    logdir = ROOT / "dgtf_memory" / "full_check_logs"
    logdir.mkdir(parents=True, exist_ok=True)
    out_path = logdir / (Path(path).stem + ".out")
    with open(out_path, "wb") as fh:
        def _spawn(flags):
            return subprocess.Popen(
                [sys.executable, str(path)], cwd=str(ROOT),
                stdout=fh, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, creationflags=flags)
        try:
            proc = _spawn(_flags)
        except OSError:
            proc = _spawn(getattr(subprocess, "CREATE_NO_WINDOW", 0))
        end = time.time() + max(1, int(timeout))
        while proc.poll() is None:
            if time.time() > end:
                try:
                    proc.kill()
                except Exception:
                    pass
                proc.wait()
                raise subprocess.TimeoutExpired(str(path), timeout)
            time.sleep(0.5)
    try:
        text = out_path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        text = ""
    proc_obj = _types.SimpleNamespace(returncode=proc.returncode,
                                       stdout=text, stderr="")
    tail = (text or "")[-1200:]
    try:
        parsed = json.loads(text or "{}")
        ok = bool(parsed.get("ok"))
    except Exception:
        ok = proc.returncode == 0
    return proc_obj, tail, ok


def _run_all():
    results = []
    for name, script, timeout in SCRIPTS:
        path = ROOT / "scripts" / script
        started = time.time()
        if not path.is_file():
            results.append({"name": name, "ok": False,
                            "error": "missing_script", "elapsed_s": 0})
            continue
        try:
            def _progress(evt, **extra):
                try:
                    import time as _pt
                    rec = {"ts": _pt.time(), "suite": name, "event": evt,
                           **extra}
                    with PROGRESS.open("a", encoding="utf-8") as _pf:
                        _pf.write(json.dumps(rec, ensure_ascii=False) + "\n")
                except Exception:
                    pass
            _progress("start")
            _app_ready(120)
            proc, tail, ok = _run_script(path, timeout)
            _progress("end", ok=bool(ok), rc=proc.returncode)
            _transient = any(x in (proc.stdout or "") + (proc.stderr or "")
                             for x in ("ConnectionResetError", "10054",
                                       "10061", "URLError",
                                       "远程主机强迫关闭", "积极拒绝"))
            _attempt = 0
            while (not ok and (_transient or not (proc.stdout or "").strip())
                   and _attempt < 2):
                _attempt += 1
                _app_ready(180)
                proc, tail, ok = _run_script(path, timeout)
                _transient = any(x in (proc.stdout or "") + (proc.stderr or "")
                                 for x in ("ConnectionResetError", "10054",
                                           "10061", "URLError",
                                           "远程主机强迫关闭", "积极拒绝"))
            results.append({"name": name, "ok": bool(ok),
                            "returncode": proc.returncode,
                            "elapsed_s": round(time.time() - started, 1),
                            "retried": _attempt > 0,
                            "tail": tail})
        except subprocess.TimeoutExpired:
            try:
                _progress("end", ok=False, rc=-1, error="timeout")
            except Exception:
                pass
            results.append({"name": name, "ok": False,
                            "error": "timeout", "timeout_s": timeout,
                            "elapsed_s": round(time.time() - started, 1)})
        except Exception as exc:  # noqa: BLE001
            try:
                _progress("end", ok=False, rc=-1,
                          error=str(exc)[:120])
            except Exception:
                pass
            results.append({"name": name, "ok": False,
                            "error": str(exc)[:200],
                            "elapsed_s": round(time.time() - started, 1)})
    out = {"ok": all(r.get("ok") for r in results),
           "passed": sum(1 for r in results if r.get("ok")),
           "total": len(results), "results": results}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


LOCK = ROOT / "dgtf_memory" / "locks" / "super_agent_full_check.lock"


def _pid_alive(pid: int) -> bool:
    if int(pid or 0) <= 0:
        return False
    try:
        if os.name == "nt":
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if h:
                ctypes.windll.kernel32.CloseHandle(h)
                return True
            return False
        os.kill(int(pid), 0)
        return True
    except Exception:
        return False


def _lock_owner_pid() -> int:
    try:
        raw = LOCK.read_text(encoding="utf-8", errors="replace")
        for part in raw.split():
            if part.startswith("pid="):
                return int(part[4:])
    except Exception:
        pass
    return 0


def _acquire_lock(wait_s: int = 900) -> int:
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    end = time.time() + max(10, int(wait_s))
    while time.time() < end:
        try:
            fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, ("pid=%s at=%s" % (
                os.getpid(), time.strftime("%Y-%m-%dT%H:%M:%S"))).encode())
            return fd
        except FileExistsError:
            owner = _lock_owner_pid()
            stale = False
            if owner and not _pid_alive(owner):
                stale = True
            try:
                if not stale and (time.time() - LOCK.stat().st_mtime) > 3600:
                    stale = True
            except Exception:
                pass
            if stale:
                try:
                    LOCK.unlink(missing_ok=True)
                    sys.stderr.write("full_check: removed stale lock pid=%s\n" % owner)
                    sys.stderr.flush()
                    continue
                except Exception:
                    pass
            sys.stderr.write("full_check: waiting for exclusive lock\n")
            sys.stderr.flush()
            time.sleep(3)
    raise TimeoutError("full_check_lock_timeout")


def main():
    fd = _acquire_lock()
    try:
        return _run_all()
    finally:
        try:
            os.close(fd)
        except Exception:
            pass
        try:
            LOCK.unlink(missing_ok=True)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
