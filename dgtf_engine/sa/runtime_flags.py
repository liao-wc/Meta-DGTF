# -*- coding: utf-8 -*-
"""SA 运行时开关集中解析（默认全关）。

存在的理由：这三个开关此前分别内联在 loop.py 与 autonomous.py 三处，
同一语义写三份 = 漂移风险，且无法单测「开关是否真的生效」。
集中到一处后，判据可以只测本模块，调用方保持一行。

纪律：**默认全关**。新增开关必须能用一个环境变量关掉，不允许默认改变既有行为。
"""
from __future__ import annotations

import os

_TRUE = ("1", "true", "on", "yes", "y")


def _flag(name: str) -> bool:
    return str(os.getenv(name, "")).strip().lower() in _TRUE


def auto_gate_enabled() -> bool:
    """DGTF_SA_AUTO_GATE：未显式指定 tests 时按变更文件自动推断门禁。"""
    return _flag("DGTF_SA_AUTO_GATE")


def compress_turns_enabled() -> bool:
    """DGTF_SA_COMPRESS_TURNS：压缩早期 user/assistant 轮次正文。"""
    return _flag("DGTF_SA_COMPRESS_TURNS")


def keep_recent_turns(default: int = 4) -> int:
    """DGTF_SA_KEEP_TURNS：保留最近几轮不压。下限 2，避免把当前轮压掉。"""
    try:
        return max(2, int(os.getenv("DGTF_SA_KEEP_TURNS", str(default)) or default))
    except (TypeError, ValueError):
        return max(2, int(default or 4))


def as_dict() -> dict:
    """当前开关状态，供审计/诊断输出。"""
    return {
        "auto_gate": auto_gate_enabled(),
        "compress_turns": compress_turns_enabled(),
        "keep_recent_turns": keep_recent_turns(),
    }
