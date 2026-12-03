# -*- coding: utf-8 -*-
"""兼容 shim：实现已迁到 Meta-DGTF 引擎侧 dgtf_engine/sa/chat_context.py。"""
from dgtf_engine.sa.chat_context import *  # noqa: F401,F403
from dgtf_engine.sa.chat_context import (  # noqa: F401
    capability_answer, finalize_answer, unsafe_claim_guard)
