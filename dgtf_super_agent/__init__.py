# -*- coding: utf-8 -*-
"""DGTF Super-Agent package（兼容入口，版本取自引擎侧）。"""
try:
    from dgtf_engine.sa.version import VERSION, SEMVER
except Exception:  # pragma: no cover - 引擎未就绪时的兜底
    VERSION = "unknown"
    SEMVER = (0, 0, 0)

__all__ = ["VERSION", "SEMVER"]
