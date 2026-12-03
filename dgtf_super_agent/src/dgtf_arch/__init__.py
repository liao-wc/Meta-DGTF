# -*- coding: utf-8 -*-
"""DGTF 完整架构（11 层）for Super Agent。

公共入口：
    from dgtf_super_agent.src import dgtf_arch
    out = dgtf_arch.run(task, ctx=..., registry=..., root=..., emit=...)
    arch = dgtf_arch.wrap_terminal_run(run, root=...)
    model = dgtf_arch.architecture_model()
    res = dgtf_arch.signoff(root, run_id, "pass", note="...")
"""
from __future__ import annotations

from dgtf_engine.sa import cache
from . import four_layer, preflight, retrieval, review, runstore, team_engine
from .contracts import LAYER_IDS, LAYERS, SCHEMA, STAGE_IDS
from .external import signoff
from .pipeline import enabled, run, wrap_terminal_run
from .view import architecture_model, run_brief, to_dispatch_result

__all__ = [
    "LAYER_IDS", "LAYERS", "SCHEMA", "STAGE_IDS",
    "run", "wrap_terminal_run", "enabled",
    "architecture_model", "run_brief", "to_dispatch_result", "signoff",
    "cache", "four_layer", "preflight", "retrieval", "review",
    "runstore", "team_engine",
]