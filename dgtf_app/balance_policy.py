# -*- coding: utf-8 -*-
"""Balance policy: warn below 2 CNY, stop autonomous background below 1 CNY."""
from __future__ import annotations

WARN_CNY = 2.0
STOP_CNY = 1.0


def evaluate(balance, warn_cny: float = WARN_CNY,
             stop_cny: float = STOP_CNY) -> dict:
    try:
        b = None if balance is None else float(balance)
    except (TypeError, ValueError):
        b = None
    if b is None:
        return {'balance': None, 'warn': False, 'stop': False,
                'reason': 'unknown_balance'}
    return {'balance': b,
            'warn': b < float(warn_cny),
            'stop': b < float(stop_cny),
            'reason': ('below_stop' if b < float(stop_cny)
                       else ('below_warn' if b < float(warn_cny) else 'ok'))}


__all__ = ['evaluate', 'WARN_CNY', 'STOP_CNY']