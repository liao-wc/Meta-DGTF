# -*- coding: utf-8 -*-
"""判据：门禁子进程不得弹出控制台窗口（Windows）。

用户实测「又弹命令窗口」。根因：scripts/_subproc_safe.py 的 run_safe 用
subprocess.Popen 却没设 CREATE_NO_WINDOW，Windows 会为每个子进程开黑窗。

判据用 GetConsoleWindow() 实测——子进程若能拿到自己的控制台句柄（非 0），
就说明弹窗了。这比读代码 grep creationflags 可靠：能抓到"标志写了但没生效"。

同时在脚本里做一次静态自检，防止以后改回无标志的 Popen。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:160] if detail else ""))
    if not cond:
        FAILED.append(name)


PROBE = (
    "import ctypes, sys\n"
    "hwnd = ctypes.windll.kernel32.GetConsoleWindow()\n"
    "sys.stdout.write(str(int(hwnd or 0)))\n"
)


def main():
    if sys.platform != "win32":
        print("SKIP 非 Windows，无控制台窗口概念")
        return 0

    sys.path.insert(0, str(ROOT / "scripts"))

    # 1) 实测：run_safe 起的子进程无独立控制台
    from _subproc_safe import run_safe
    code, out = run_safe([sys.executable, "-c", PROBE], timeout=60)
    hwnd = out.strip()
    check("run_safe 子进程无独立控制台窗口", hwnd == "0",
          "rc=%r GetConsoleWindow=%r" % (code, hwnd))

    # 2) 静态：run_safe 的 Popen 带隐藏标志（防以后改回）
    #    注意不能用 subprocess\.Popen\((.*?)\) 非贪婪匹配——Popen 实参里
    #    本身含括号（如 getattr(...)），会把块截断导致假红。
    #    改为：统计 Popen 出现次数，与 creationflags=_NOWIN 出现次数对齐。
    src = (ROOT / "scripts" / "_subproc_safe.py").read_text(encoding="utf-8")
    check("源码声明了 _NOWIN", "_NOWIN" in src)
    check("源码按平台取 CREATE_NO_WINDOW", "CREATE_NO_WINDOW" in src)
    n_popen = src.count("subprocess.Popen(")
    n_flag = src.count("creationflags=_NOWIN")
    # taskkill 的 subprocess.run 也带标志，故 n_flag >= n_popen 即可
    check("每个 Popen 都带 creationflags=_NOWIN", n_popen >= 1 and n_flag >= n_popen,
          "Popen=%d flags=%d" % (n_popen, n_flag))

    # 3) 常驻/高频路径逐个检查：每个 Popen 调用块内必须有 creationflags
    #    （覆盖 2026-12-11 修的 6 处；这些是真会弹窗的地方）
    CRITICAL = [
        "dgtf_engine/sa/sa_core.py",
        "dgtf_engine/sa/chat_orchestrator.py",
        "dgtf_app/agent_console.py",
        "dgtf_app/agent_scheduler.py",
        "scripts/_subproc_safe.py",
    ]
    missing = []
    total = 0
    for rel in CRITICAL:
        p = ROOT / rel
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        for i, ln in enumerate(lines):
            if "subprocess.Popen(" not in ln:
                continue
            total += 1
            block = "\n".join(lines[i:i + 10])
            # **kwargs / **kw 形态：标志在调用前几行设好，回文件里确认
            if "**kwargs" in block:
                ok = 'kwargs["creationflags"]' in text
            elif "**kw" in block:
                ok = 'kw["creationflags"]' in text
            else:
                ok = ("creationflags" in block or "startupinfo" in block)
            if not ok:
                missing.append("%s:%d" % (rel, i + 1))
    check("常驻路径 Popen 均有窗口抑制", not missing,
          "缺 %d 处: %s" % (len(missing), missing[:5]) if missing
          else "检查 %d 个 Popen" % total)
    check("常驻路径确有 Popen 被检查", total >= 6, "total=%d" % total)

    # 4) 变异体自检：确认上面的扫描能抓到缺标志的调用
    body = ("import subprocess\n"
            "def f():\n"
            "    return subprocess.Popen([\"x\"], stdout=None)\n")
    mutant_missing = []
    blines = body.splitlines()
    for i, ln in enumerate(blines):
        if "subprocess.Popen(" in ln:
            block = "\n".join(blines[i:i + 10])
            if "creationflags" not in block:
                mutant_missing.append(i + 1)
    check("扫描器能抓到缺标志变异体", len(mutant_missing) == 1,
          str(mutant_missing))

    print("\nTOTAL %d · FAIL %d" % (7, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
