# -*- coding: utf-8 -*-
"""Compatibility shim: the implementation lives in xiaosa.py.

Do not add implementation here. 小SA is the single module for
self-model + mission + controlled self-iteration.
"""
from dgtf_engine.sa.xiaosa import *  # noqa: F401,F403
from dgtf_engine.sa.xiaosa import __all__ as _xiaosa_all

__all__ = list(_xiaosa_all)
