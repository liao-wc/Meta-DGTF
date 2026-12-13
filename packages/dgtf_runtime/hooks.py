# -*- coding: utf-8 -*-
"""DGTF runtime · 四个钩子的协议定义。

设计约束（与 B_api_contract.md 一致）：
- 钩子是纯函数：不读环境变量、不发网络、不写文件；
- LLM/检索/存储一律由调用方注入或在上层实现；
- 失败必须抛异常，不允许返回半成品冒充成功。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


class HookError(RuntimeError):
    """钩子实现自身失败（区别于契约不满足）。"""


@dataclass(frozen=True)
class HookContext:
    """单次钩子调用的只读上下文。"""

    question: str
    stage: str                      # "0" | "1" | "both" | "all"
    attempt: int                    # 从 1 开始；重试时递增
    config: dict[str, Any] = field(default_factory=dict)


class Hook(Protocol):
    """所有钩子的统一签名。

    ``upstream`` 只包含上游产物，按关键字传入：
    - stage="0"    : 无
    - stage="1"    : aspects
    - stage="both" : aspects, answers, coverage
    - stage="all"  : aspects, answers, coverage, claims, defeated,
                     undecided, tension_score, synthesis
    """

    def __call__(self, ctx: HookContext, **upstream: Any) -> dict[str, Any]:
        ...
