# -*- coding: utf-8 -*-
"""Local clock context: the only trusted time source for Super Agent."""
from __future__ import annotations

import datetime as _dt
import time as _time


def now_line() -> str:
    try:
        now = _dt.datetime.now().astimezone()
        off = now.strftime("%z")
        tz = _time.tzname[0] if _time.tzname else "local"
        return ("当前本地时间：%s %s（%s）。涉及今天/日期/现在/几点的问题，"
                "必须优先使用这个真实系统时间，不要声称无法读取时钟。"
                % (now.strftime("%Y-%m-%d %H:%M:%S"), off, tz))
    except Exception:
        return ("当前本地时间：%s（local）。涉及日期/时间的问题必须使用这个真实时间。"
                % _time.strftime("%Y-%m-%d %H:%M:%S"))


def today() -> str:
    try:
        return _dt.datetime.now().astimezone().strftime("%Y-%m-%d")
    except Exception:
        return _time.strftime("%Y-%m-%d")
