# -*- coding: utf-8 -*-
"""DSH time-context 的 SA 适配：给 Agent 提供稳定、可注入的当前时间上下文。

放在 user 动态段而不是 system，避免破坏 system prompt 的跨轮前缀缓存。
"""
from __future__ import annotations

import datetime as _dt
import time as _time


def context(now=None) -> dict:
    if now is None:
        dt = _dt.datetime.now().astimezone()
        ts = _time.time()
    elif isinstance(now, _dt.datetime):
        dt = now
        ts = now.timestamp()
    else:
        ts = float(now)
        dt = _dt.datetime.fromtimestamp(ts).astimezone()
    off = dt.utcoffset()
    off_s = ""
    if off is not None:
        total = int(off.total_seconds())
        sign = "+" if total >= 0 else "-"
        total = abs(total)
        off_s = "%s%02d:%02d" % (sign, total // 3600, (total % 3600) // 60)
    weekdays = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")
    return {
        "iso": dt.isoformat(timespec="seconds"),
        "date": dt.strftime("%Y-%m-%d"),
        "time": dt.strftime("%H:%M:%S"),
        "weekday": weekdays[dt.weekday()],
        "timezone": getattr(dt.tzinfo, "key", "") or str(dt.tzname() or ""),
        "utc_offset": off_s,
        "timestamp": ts,
    }


def line(now=None) -> str:
    c = context(now)
    return "当前时间：%s %s（%s UTC%s），时区：%s" % (
        c["date"], c["time"], c["weekday"], c["utc_offset"],
        c["timezone"] or "本地")


def prompt_block(now=None) -> str:
    return "[时间上下文]\n" + line(now) + "\n"
