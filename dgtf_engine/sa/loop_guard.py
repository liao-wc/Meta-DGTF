# -*- coding: utf-8 -*-
"""SA 重复动作熔断（stuck-loop guard）。

前沿实践：Agent 卡死常见形态是「同一工具+同一参数连续重复调用」——不是模型不会答，
而是执行层没有熔断。本模块按连续相同 (tool, args) 计数，达到阈值直接短路，
把「重复动作已拦截，请换策略」作为 tool 结果返回给模型；换动作/参数即重置。
纯函数/状态机，不调 LLM、不改工具返回值。
"""
from __future__ import annotations

import hashlib
import json

DEFAULT_MAX_STREAK = 3


def canonical_args(args) -> str:
    try:
        return json.dumps(args or {}, sort_keys=True, ensure_ascii=False,
                          separators=(",", ":"), default=str)[:4000]
    except Exception:  # noqa: BLE001
        return str(args or "")[:4000]


class LoopGuard:
    def __init__(self, max_streak: int = DEFAULT_MAX_STREAK):
        self.max_streak = max(2, int(max_streak or DEFAULT_MAX_STREAK))
        self._last = ""
        self._streak = 0

    def check(self, tool: str, args) -> dict:
        raw = "%s|%s" % (str(tool or ""), canonical_args(args))
        key = hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:16]
        if key == self._last:
            self._streak += 1
        else:
            self._last = key
            self._streak = 1
        return {
            "blocked": bool(self._streak >= self.max_streak),
            "streak": self._streak,
            "max_streak": self.max_streak,
            "tool": str(tool or ""),
            "key": key,
        }

    def reset(self) -> None:
        self._last = ""
        self._streak = 0
