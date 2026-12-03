# -*- coding: utf-8 -*-
"""DSec-lite 执行沙箱：临时 cwd、最小环境、进程树 Job、超时、stdin、审计。

不是 Windows Sandbox/容器级隔离；提供可验证的进程级隔离与高风险拦截。
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

AUDIT_DIR = Path("dgtf_memory") / "dsec_sandbox"
RISK_PATTERNS = (
    "rm -rf", "rm -fr", "del /s", "rd /s", "format ", "shutdown", "reboot",
    "reg add", "reg delete", "schtasks", "taskkill", "stop-process",
    "invoke-expression", "iex(", "-enc ", "curl ", "wget ", "nc ", "ssh ",
)
ENV_ALLOW = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP",
             "PYTHONIOENCODING", "PYTHONUTF8", "USERPROFILE", "HOMEDRIVE",
             "HOMEPATH", "COMSPEC", "PATHEXT")


def risk_reasons(command: str) -> list:
    low = (" " + str(command or "").lower() + " ")
    return [p for p in RISK_PATTERNS if p in low]


def _split(command) -> list:
    if isinstance(command, (list, tuple)):
        return [str(x) for x in command]
    return shlex.split(str(command or ""), posix=True)


def _job_assign(pid: int):
    """尽力把子进程放进 Job 并 KILL_ON_JOB_CLOSE；失败返回 None。"""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64),
                        ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t),
                        ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t),
                        ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]
        class IO(ctypes.Structure):
            _fields_ = [("ReadOperationCount", ctypes.c_uint64),
                        ("WriteOperationCount", ctypes.c_uint64),
                        ("OtherOperationCount", ctypes.c_uint64),
                        ("ReadTransferCount", ctypes.c_uint64),
                        ("WriteTransferCount", ctypes.c_uint64),
                        ("OtherTransferCount", ctypes.c_uint64)]
        class EXT(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC),
                        ("IoInfo", IO),
                        ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]
        info = EXT()
        info.BasicLimitInformation.LimitFlags = 0x00002000  # KILL_ON_JOB_CLOSE
        info.BasicLimitInformation.ActiveProcessLimit = 16
        k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
        h = k32.OpenProcess(0x0100 | 0x0400, False, int(pid))  # SET_QUOTA? actually
        if h and k32.AssignProcessToJobObject(job, h):
            return job
        if h:
            k32.CloseHandle(h)
        k32.CloseHandle(job)
        return None
    except Exception:
        return None


def run(command, *, root=".", timeout_s: float = 30.0,
        input_text: str = "", allow_risk: bool = False,
        env: dict | None = None, max_output: int = 20000) -> dict:
    cmd = str(command)
    reasons = risk_reasons(" ".join(_split(cmd)) if not isinstance(command, str) else cmd)
    if reasons and not allow_risk:
        return {"ok": False, "blocked": True, "reasons": reasons,
                "error": "risk_blocked", "command": cmd}
    argv = _split(command)
    if not argv:
        return {"ok": False, "error": "empty_command"}
    base = Path(root).resolve()
    d = base / AUDIT_DIR
    d.mkdir(parents=True, exist_ok=True)
    sid = "dsec-" + uuid.uuid4().hex[:12]
    run_dir = d / sid
    run_dir.mkdir(parents=True, exist_ok=True)
    safe_env = {}
    for k in ENV_ALLOW:
        if os.environ.get(k) is not None:
            safe_env[k] = os.environ[k]
    safe_env.update(env or {})
    flags = 0
    if os.name == "nt":
        flags = 0x08000000 | 0x00000200  # CREATE_NO_WINDOW | NEW_PROCESS_GROUP
    t0 = time.time()
    timed_out = False
    out = err = ""
    rc = None
    try:
        p = subprocess.Popen(argv, cwd=str(run_dir), env=safe_env,
                             stdin=subprocess.PIPE if input_text else subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding="utf-8", errors="replace",
                             creationflags=flags)
        _job_assign(p.pid)
        try:
            out, err = p.communicate(input=input_text or None,
                                     timeout=max(0.1, float(timeout_s)))
            rc = p.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                p.kill()
            except Exception:
                pass
            out, err = p.communicate()
            rc = -9
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300]),
                "command": cmd, "run_id": sid}
    ms = int((time.time() - t0) * 1000)
    out_s = (out or "")[:max_output]
    err_s = (err or "")[:max_output]
    rec = {"schema": "dgtf.dsec.sandbox.v1", "run_id": sid,
           "command": cmd, "argv": argv, "cwd": str(run_dir),
           "rc": rc, "timed_out": timed_out, "ms": ms,
           "stdout": out_s, "stderr": err_s,
           "risk_reasons": reasons, "allow_risk": bool(allow_risk),
           "ts": time.time()}
    try:
        with (d / "audit.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    except Exception:
        pass
    return {"ok": (rc == 0 and not timed_out) if not timed_out else False,
            "blocked": False, "run_id": sid, "command": cmd,
            "rc": rc, "timed_out": timed_out, "ms": ms,
            "stdout": out_s, "stderr": err_s, "cwd": str(run_dir)}
