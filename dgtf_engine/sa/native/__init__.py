# -*- coding: utf-8 -*-
"""DGTF native architecture runtime (1:1 port of the three-plane reference).

知识面 MemoryLake × 控制面 LayerScheduler/JumpStack × 执行面四层契约。
本包直接复用 dgtf_v2_port 的原版模块，不重写契约/状态机。
"""
from .runtime import DGTFNativeRuntime, run_native
from .executor import LayerExecutor, ReferenceExecutor

__all__ = ["DGTFNativeRuntime", "run_native", "LayerExecutor",
           "ReferenceExecutor"]
