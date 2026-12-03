# -*- coding: utf-8 -*-
"""兼容 shim：实现已迁到 Meta-DGTF 引擎侧 dgtf_engine/sa/sa_core.py。"""
from dgtf_engine.sa.sa_core import *  # noqa: F401,F403
from dgtf_engine.sa.sa_core import (  # noqa: F401
    _cloud_answer_result, run_core)
