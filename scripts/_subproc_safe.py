# -*- coding: utf-8 -*-
"""带进程树终止的安全子进程调用（Windows）。

为什么需要
----------
项目里大量`subprocess.run(timeout=...)`：超时只杀直接子进程；若孙进程仍持有
stdout/stderr 管道，`communicate()` 的收尾等待会无限阻塞 —— 实测
`test_train_guard.py` 的子进程超时后仍挂 30 分钟，并持有 local_chain 串行锁，
导致 `final_acceptance` 永不完成、后续 engine 任务全部排队。

本模块在超时后用 `taskkill /F /T` 终止整个进程树，再以短超时回收管道，
返回 `"timeout"` 作为 returncode（调用方据此判 FAIL/SKIP）。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# ★ Windows 下必须抑制子进程控制台窗口，否则每跑一个门禁就弹一次黑窗。
#   非 Windows 平台没有该常量，保持 0。
_NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def run_safe(args, cwd=None, env=None, timeout: float = 180.0,
             encoding: str = "utf-8") -> tuple:
    """返回 (returncode | "timeout", combined_output)。永不无限阻塞。"""
    cmd = [str(a) for a in args]
    proc = subprocess.Popen(
        cmd, cwd=str(cwd or ROOT), env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding=encoding, errors="replace",
        creationflags=_NOWIN)
    try:
        out, _ = proc.communicate(timeout=float(timeout))
        return proc.returncode, out or ""
    except subprocess.TimeoutExpired:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, timeout=30,
                           creationflags=_NOWIN)
        except Exception:  # noqa: BLE001
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass
        try:
            out, _ = proc.communicate(timeout=10)
        except Exception:  # noqa: BLE001
            out = ""
        return "timeout", ("TIMEOUT after %ss\n" % timeout) + (out or "")