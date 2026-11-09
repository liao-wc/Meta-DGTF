# -*- coding: utf-8 -*-
"""真实 V2StandaloneLayerExecutor 的注入入口（不 import 时零副作用）。"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def load_v2_executor(project_root: str | Path | None = None, llm=None,
                     use_v1_prompts: bool = True):
    root = Path(project_root or os.getenv("DGTF_PROJECT_ROOT")
                or Path(__file__).resolve().parent.parent).resolve()
    engine = root / "dgtf_engine"
    if str(engine) not in sys.path:
        sys.path.insert(0, str(engine))
    from dgtf_v2.execution_plane import V2StandaloneLayerExecutor
    return V2StandaloneLayerExecutor(llm, use_v1_prompts=use_v1_prompts,
                                     guard_retry=True, prompt_chain=True)
