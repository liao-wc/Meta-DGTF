# -*- coding: utf-8 -*-
"""DGTF runtime · engine-only 可复用内核（原型）。

只依赖 Python 标准库。与生产 App / 本地模型 / Super Agent 无导入关系。

用法::

    from dgtf_runtime import DGTFRuntime, HookContext

    rt = DGTFRuntime({"potential": my_potential, ...})
    result = rt.run("问题", {"route": ["0", "1", "both", "all"]})
"""

from .hooks import Hook, HookContext, HookError
from .runtime import (DGTFRuntime, RunResult, RuntimeContractError, SCHEMA,
                      STAGES, validate_stage)

__all__ = [
    "DGTFRuntime",
    "Hook",
    "HookContext",
    "HookError",
    "RunResult",
    "RuntimeContractError",
    "SCHEMA",
    "STAGES",
    "validate_stage",
]

__version__ = "0.1.0"
