# -*- coding: utf-8 -*-
"""兼容 shim：实现已迁到 Meta-DGTF 引擎侧 dgtf_engine/sa/permission_policy.py。"""
import importlib as _importlib

_impl = _importlib.import_module("dgtf_engine.sa.permission_policy")


def __getattr__(name):
    return getattr(_impl, name)


def __dir__():
    return dir(_impl)
