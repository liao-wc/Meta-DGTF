# -*- coding: utf-8 -*-
"""子进程解释器解析：所有门禁/检查脚本统一从这里取「用哪个 python 跑项目代码」。

★ 为什么需要这个模块（2026-11-24）：
  fast_gate 及各类 check 一律用 `sys.executable` 起子进程。当外层由 PATH 上的
  精简解释器拉起时（例如 WorkBuddy managed python 3.13.12，没有 yaml/openai），
  子进程检查会成片假红，而且 app_startup_budget_check 会因为拉起即崩的 server
  白等两轮预算窗口 —— 实测 41 项里 6 项红、整门禁耗时 18 分 13 秒，正确环境下
  41/41、约 1 分钟。

  「用哪个 python」是同一条语义，两处各解析一次必然漂移（历史事故模式），
  所以集中到这里：pick_python() 负责探测并给出证据，child_python() 供门禁调用。

解析顺序：DGTF_SERVER_PYTHON 显式覆盖 → 当前解释器 → PATH 上的 python3/python/py
          → 常见安装目录（Windows Local\\Programs\\Python、C:\\Python3*、/usr/bin）。
探测判据：该解释器能 `import` 调用方声明的依赖（默认 `import yaml`，因为
          dgtf_app/server.py 顶层就 import yaml）。
"""
from __future__ import annotations

import glob
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_DEFAULT_REQUIRED = "import yaml"
_CACHE: dict = {}


def _is_launcher(py: str) -> bool:
    """是否为 py launcher（Windows py.exe）。

    ★ 必须排除（2026-11-24 实测）：py launcher 执行**带 shebang 的脚本**时会按
      shebang 里的 `python3` 去 PATH 找解释器，而 `py -c "import yaml"` 走的是默认
      解释器 —— 于是「探测通过、实际无 yaml」。scripts/local_model/audit_config_keys.py
      第一行 `#!/usr/bin/env python3` 就是这样在 fast_gate 里稳定假红的。
      探测口径与实际调用口径不一致的解释器，不能进候选名单。
    """
    stem = os.path.basename(py).lower()
    return stem in ("py", "py.exe")


def _works(py: str, required: str) -> bool:
    """该解释器能否 import 调用方声明的依赖。

    用**脚本形态**探测（临时 .py 文件 + 子进程），与门禁真实调用形态一致；
    `-c` 形态会被 launcher/shebang 差异掩盖。
    """
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(suffix=".py", prefix="dgtf_pyprobe_")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("%s\nimport sys\nsys.exit(0)\n" % required)
        r = subprocess.run([py, tmp], capture_output=True, timeout=25)
        return r.returncode == 0
    except Exception:  # noqa: BLE001
        return False
    finally:
        if tmp:
            try:
                os.unlink(tmp)
            except Exception:  # noqa: BLE001
                pass


def _candidates() -> list:
    cands = []
    env_py = os.environ.get("DGTF_SERVER_PYTHON", "").strip()
    if env_py:
        cands.append(env_py)
    cands.append(sys.executable)
    for name in ("python3", "python"):
        p = shutil.which(name)
        if p:
            cands.append(p)
    # 具体安装路径优先于任何 launcher：这些是真身解释器，shebang 无从干扰。
    home = Path.home()
    for pat in (
        str(home / "AppData" / "Local" / "Programs" / "Python" / "Python3*" / "python.exe"),
        r"C:\Python3*\python.exe",
        "/usr/bin/python3*",
    ):
        cands.extend(sorted(glob.glob(pat), reverse=True))
    return [c for c in cands if not _is_launcher(c)]


def pick_python(required: str = _DEFAULT_REQUIRED):
    """挑一个能满足依赖的解释器。返回 (路径|None, 探测记录)。

    探测记录进证据文件，避免「用的哪个 python」不可审计。
    """
    tried = []
    seen = set()
    for py in _candidates():
        try:
            key = os.path.normcase(os.path.abspath(py))
        except Exception:  # noqa: BLE001
            continue
        if not key or key in seen:
            continue
        seen.add(key)
        if not (os.path.isfile(py) or shutil.which(py)):
            continue
        ok = _works(py, required)
        tried.append({"python": py, "ok": ok})
        if ok:
            return py, tried
    return None, tried


def child_python(required: str = _DEFAULT_REQUIRED) -> str:
    """门禁起子进程该用的 python。找不到合格的退回 sys.executable 并告警。

    退回是有意的：宁可让检查在退化环境下如实红，也不要静默不跑。
    """
    key = ("child", required)
    if key in _CACHE:
        return _CACHE[key]
    py, tried = pick_python(required)
    if py is None:
        sys.stderr.write(
            "[child_python] WARN: 找不到满足 `%s` 的解释器，退回 %s；"
            "依赖缺失的检查可能假红。probes=%s\n"
            % (required, sys.executable,
               [t["python"] for t in tried[-4:]]))
        py = sys.executable
    _CACHE[key] = py
    return py
