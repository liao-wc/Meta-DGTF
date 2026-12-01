# -*- coding: utf-8 -*-
"""Deterministic task fast lane: answer trivial arithmetic without the engine."""
from __future__ import annotations
import re

_ARITH = re.compile(r'(-?\d+(?:\.\d+)?)\s*([+\-*/×÷])\s*(-?\d+(?:\.\d+)?)')


def answer(question: str):
    q = str(question or '').strip()
    if not q or len(q) > 120:
        return None
    m = _ARITH.search(q)
    if not m:
        return None
    a, op, b = float(m.group(1)), m.group(2), float(m.group(3))
    try:
        if op == '+': r = a + b
        elif op == '-': r = a - b
        elif op in ('*', '×'): r = a * b
        else:
            if b == 0:
                return None
            r = a / b
    except Exception:  # noqa: BLE001
        return None
    if abs(r - round(r)) < 1e-12:
        return str(int(round(r)))
    return ('%.6f' % r).rstrip('0').rstrip('.')


__all__ = ['answer']