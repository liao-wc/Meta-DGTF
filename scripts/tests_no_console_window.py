# -*- coding: utf-8 -*-
"""判据：子进程不得弹出控制台窗口（Windows）。

用户实测「又弹命令窗口」。根因：subprocess.Popen 没设 CREATE_NO_WINDOW，
Windows 每起一个子进程分配一个控制台窗口。

两层判据：
1. **实测**：run_safe 起的子进程调 GetConsoleWindow()，必须返回 0。
   比 grep 源码可靠——能抓到「标志写了但没生效」。
2. **全局静态**：扫 dgtf_app/dgtf_engine/scripts 全部 Popen，
   缺 creationflags/startupinfo 且非 ** 展开的，一律判红。
   扫描逻辑与补丁工具共用 scripts/_popen_scan.py（同一语义只解析一处）。

附变异体自检，防止扫描器变成恒绿。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAILED = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (" | " + str(detail)[:170] if detail else ""))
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
    check("run_safe 子进程无独立控制台窗口", out.strip() == "0",
          "rc=%r GetConsoleWindow=%r" % (code, out.strip()))

    # 2) 全局静态：所有 Popen 都有窗口抑制
    from _popen_scan import find_popen_calls, scan_tree
    rows = scan_tree(ROOT)
    total_calls = sum(r["total"] for r in rows)
    missing = [(r["file"], r["missing"]) for r in rows if r["missing"]]
    if missing:
        check("全仓 Popen 均有窗口抑制", False,
              "缺 %d 文件: %s" % (len(missing), [str(f) for f, _ in missing[:4]]))
    else:
        check("全仓 Popen 均有窗口抑制", True,
              "检查 %d 文件 / %d 个 Popen" % (len(rows), total_calls))
    check("扫描确实覆盖到 Popen", total_calls >= 100, "total=%d" % total_calls)

    # 3) 变异体自检：临时造一个缺标志的 Popen，扫描必须报缺失
    import tempfile
    body = ("import subprocess\n"
            "def f():\n"
            "    return subprocess.Popen([\"x\"], stdout=None)\n")
    with tempfile.TemporaryDirectory() as td:
        mp = Path(td) / "m_bad.py"
        mp.write_text(body, encoding="utf-8")
        calls = find_popen_calls(mp)
        bad = [c for c in calls if not c["has_flag"] and not c["has_star"]]
        check("变异体能被抓到", len(calls) == 1 and len(bad) == 1, str([c["has_flag"] for c in calls]))

    # 4) 变异体对照：带标志的调用不应被误判
    body_ok = ("import subprocess\n"
               "def g():\n"
               "    return subprocess.Popen([\"x\"],\n"
               "        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))\n")
    with tempfile.TemporaryDirectory() as td:
        mp = Path(td) / "m_ok.py"
        mp.write_text(body_ok, encoding="utf-8")
        calls = find_popen_calls(mp)
        bad = [c for c in calls if not c["has_flag"] and not c["has_star"]]
        check("带标志调用不误判", len(calls) == 1 and not bad, str([c["has_flag"] for c in calls]))

    # 5) 字符串里的 subprocess.Popen 字样不算（tokenize 精确性）
    body_str = "X = 'subprocess.Popen([1])'\n"
    with tempfile.TemporaryDirectory() as td:
        mp = Path(td) / "m_str.py"
        mp.write_text(body_str, encoding="utf-8")
        check("字符串里的字样不算调用", find_popen_calls(mp) == [])

    print("\nTOTAL %d · FAIL %d" % (6, len(FAILED)))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
