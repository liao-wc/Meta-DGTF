# -*- coding: utf-8 -*-
"""守护脚本新鲜度门禁：运行中的 supervisor 是否加载了磁盘上的最新实现。

背景（真实事故）：2026-12-01 给 scripts/app_service_supervisor.py 加了「拉起前
py_compile 语法预检」，但运行中的守护是更早启动的旧进程，修复从未生效，
之后仍照常把编辑中间态的 server.py 拉起并崩溃。

判据：
- 无 dgtf_memory/app_supervisor_build.json / 无存活 supervisor ⇒ 跳过（PASS，不算红）；
- 记录里的 build 与磁盘脚本 sha 前 12 位不一致 ⇒ FAIL（提示重启守护）；
- dgtf_memory/server_syntax_error.json 存在且较新 ⇒ 仅打印提示（不判红，
  因为并发编辑期间它本就会出现，判红会把「正在编辑」误伤成故障）。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD_FILE = ROOT / 'dgtf_memory' / 'app_supervisor_build.json'
SCRIPT = ROOT / 'scripts' / 'app_service_supervisor.py'
SYNTAX_MARK = ROOT / 'dgtf_memory' / 'server_syntax_error.json'


def _sha12(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    except Exception:  # noqa: BLE001
        return ''


def _pid_alive(pid) -> bool:
    try:
        pid = int(pid or 0)
    except Exception:  # noqa: BLE001
        return False
    if pid <= 0:
        return False
    if os.name == 'nt':
        try:
            import ctypes
            from ctypes import wintypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if not h:
                return False
            code = wintypes.DWORD()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            return bool(ok) and int(code.value) == 259
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except Exception:  # noqa: BLE001
        return False


def main() -> int:
    cur = _sha12(SCRIPT)
    if not BUILD_FILE.is_file():
        print('supervisor_fresh: 跳过（无 build 记录，守护可能未运行）')
        return 0
    try:
        rec = json.loads(BUILD_FILE.read_text(encoding='utf-8'))
    except Exception as exc:  # noqa: BLE001
        print('supervisor_fresh: build 记录不可读：%s' % exc)
        return 1
    pid = rec.get('pid')
    run_build = str(rec.get('build') or '')
    if not _pid_alive(pid):
        print('supervisor_fresh: 跳过（记录 pid=%s 已不存活，属历史记录）' % pid)
        return 0
    if run_build != cur:
        print('supervisor_fresh: FAIL 守护加载的是旧代码 pid=%s build=%s，磁盘=%s'
              % (pid, run_build or '?', cur or '?'))
        print('  → 重启守护使新代码生效：')
        print('    Stop-Process -Id %s -Force; Start-Process pythonw -ArgumentList \'-u\',\'scripts/app_service_supervisor.py\',\'--interval\',\'10\' -WorkingDirectory .' % pid)
        return 1
    note = ''
    try:
        if SYNTAX_MARK.is_file():
            age = time.time() - SYNTAX_MARK.stat().st_mtime
            if age < 900:
                note = '；提示：server.py 近 %.0fs 内有语法错误记录（编辑中间态）' % age
    except Exception:  # noqa: BLE001
        pass
    print('supervisor_fresh: PASS pid=%s build=%s%s' % (pid, run_build, note))
    return 0


if __name__ == '__main__':
    sys.exit(main())