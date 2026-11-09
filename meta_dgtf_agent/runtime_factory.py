# -*- coding: utf-8 -*-
"""真实后端装配：V2 LLM + V2 executor + Agent adapter。"""
from __future__ import annotations

import os
from pathlib import Path

from .executors import V2StandaloneExecutorAdapter


def build_v2_step_executor(project_root=None, env_root=None,
                           use_v1_prompts: bool = False):
    root = Path(project_root or Path(__file__).resolve().parent.parent).resolve()
    env_root = Path(env_root or os.getenv("DGTF_ENV_ROOT")
                    or r"D:\Meta-DGTF-道生三阶模型").resolve()
    import sys
    for p in (str(root), str(root / "dgtf_engine")):
        if p not in sys.path:
            sys.path.insert(0, p)
    from dgtf_v2.runtime import V2LLM
    from .v2_loader import load_v2_executor
    config = {
        "api": {"timeout": 120, "max_retries": 1},
        "web_search": {"enabled": False},
        "scheduler": {"v2": {"prompt_chain": False,
                             "layer_internal": False}},
        "actions": {"all_v2": False},
        "runtime": {"web": "off", "thinking": "off"},
    }
    llm = V2LLM(config, root=env_root, thinking="disabled")
    ex = load_v2_executor(project_root=root, llm=llm,
                          use_v1_prompts=use_v1_prompts)
    return (V2StandaloneExecutorAdapter(ex, {"0": 1, "1": 1,
                                             "both": 1, "all": 1}), llm)
