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


def _app_server_fresh() -> tuple:
    """★ 2026-12-12 补的盲区：运行中的 App server.py 是否比磁盘旧。

    原判据只比对 supervisor **脚本自身**的 sha，不检查真正服务请求的
    `dgtf_app/server.py`。于是改了 server.py 但没重启 App 时门禁照绿，
    运行中的却是旧代码——实测造成 `sa_arch_e2e` 断连，注入诊断后重启
    同一判据立刻退出码 0（证明是「守护加载旧代码」，不是业务 bug）。

    做法：精确定位**真正 LISTEN 8765** 的进程（不能按 cmdline 猜——supervisor
    会留下多个同名僵尸/中间态进程），比它的启动时间与 server.py 的 mtime。
    返回 (status, detail)，status ∈ ok / stale / skip。
    """
    srv = ROOT / 'dgtf_app' / 'server.py'
    if not srv.is_file():
        return 'skip', 'server.py 不存在'
    port = 8765
    try:
        import os as _os
        port = int(_os.environ.get('DGTF_APP_PORT') or 8765)
    except Exception:  # noqa: BLE001
        pass
    try:
        import psutil  # 系统 python 有（见 fast_gate 依赖口径）
    except Exception as exc:  # noqa: BLE001
        return 'skip', 'psutil 不可用：%s' % exc
    pids = set()
    try:
        for c in psutil.net_connections(kind='inet'):
            if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port == port and c.pid:
                pids.add(c.pid)
    except Exception as exc:  # noqa: BLE001
        return 'skip', '枚举监听端口失败：%s' % exc
    if not pids:
        return 'skip', '无进程监听 %d（App 未启动）' % port
    mt = srv.stat().st_mtime
    worst = None
    for pid in pids:
        try:
            p = psutil.Process(pid)
            ct = p.create_time()
            if mt > ct + 2.0:  # 2s 容忍：编辑原子替换与进程启动的竞态
                if worst is None or (mt - ct) > (mt - worst[1]):
                    worst = (pid, ct)
        except Exception:  # noqa: BLE001
            continue
    if worst is None:
        return 'ok', 'pid=%s 启动不早于 server.py 磁盘版本' % sorted(pids)
    pid, ct = worst
    return ('stale',
            'pid=%s 监听 %d，启动于 %s，但 server.py 磁盘更新于 %s（旧 %.0fs）：'
            '**运行中的是旧代码**。判据实测曾因此误判 sa_arch_e2e 断连。'
            '→ 重启 App：powershell -File scripts/start_app.ps1 -Stop；'
            '再 powershell -File scripts/start_app.ps1 -NoBrowser'
            % (pid, port,
               time.strftime('%H:%M:%S', time.localtime(ct)),
               time.strftime('%H:%M:%S', time.localtime(mt)), mt - ct))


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
    # ★ server.py 新鲜度：supervisor 脚本新 ≠ 它拉起的 server.py 也新。
    st, detail = _app_server_fresh()
    if st == 'stale':
        print('supervisor_fresh: FAIL server.py 旧代码仍在跑 —— %s' % detail)
        return 1
    if st == 'ok':
        note += '；' + detail
    else:
        note += '；server.py 新鲜度跳过（%s）' % detail
    print('supervisor_fresh: PASS pid=%s build=%s%s' % (pid, run_build, note))
    return 0


if __name__ == '__main__':
    sys.exit(main())