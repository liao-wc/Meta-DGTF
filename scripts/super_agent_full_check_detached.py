#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Launch the full Super Agent gate as a detached process.

DSH GUI restarts must not kill a long acceptance run. The child is detached
from this process tree and writes JSON to a durable file.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "_fullcheck_detached.out"))
    ap.add_argument("--err", default=str(ROOT / "_fullcheck_detached.err"))
    a = ap.parse_args()
    out = Path(a.out)
    err = Path(a.err)
    out.parent.mkdir(parents=True, exist_ok=True)
    flags = 0
    if sys.platform == "win32":
        flags = (subprocess.DETACHED_PROCESS
                 | subprocess.CREATE_NEW_PROCESS_GROUP
                 | subprocess.CREATE_NO_WINDOW
                 | 0x01000000)  # CREATE_BREAKAWAY_FROM_JOB
    f_out = open(out, "w", encoding="utf-8")
    f_err = open(err, "w", encoding="utf-8")
    try:
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "scripts" / "super_agent_full_check.py")],
            cwd=str(ROOT), stdout=f_out, stderr=f_err, stdin=subprocess.DEVNULL,
            creationflags=flags, close_fds=True)
    except OSError:
        # Job 禁止 breakaway 时退化为普通 detached。
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "scripts" / "super_agent_full_check.py")],
            cwd=str(ROOT), stdout=f_out, stderr=f_err, stdin=subprocess.DEVNULL,
            creationflags=flags & ~0x01000000, close_fds=True)
    print(json.dumps({"ok": True, "pid": proc.pid,
                      "out": str(out), "err": str(err)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
