# -*- coding: utf-8 -*-
"""DGTF runtime · 适配器命名空间。

只有 ``openai_compat`` 一个可选适配器；它不进入 runtime 的导入路径。
"""
from .openai_compat import LLMError, make_llm, redact

__all__ = ["LLMError", "make_llm", "redact"]
