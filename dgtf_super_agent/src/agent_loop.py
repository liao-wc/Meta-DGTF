# -*- coding: utf-8 -*-
"""兼容 shim：实现已迁到 Meta-DGTF 引擎侧 dgtf_engine/sa/agent_loop.py。

PEP 562 转发：旧代码 import 本模块后，公开和私有属性都会转发到引擎实现。
"""
import importlib as _importlib

_impl = _importlib.import_module("dgtf_engine.sa.agent_loop")


def __getattr__(name):
    return getattr(_impl, name)


def __dir__():
    return dir(_impl)
