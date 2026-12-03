# -*- coding: utf-8 -*-
"""SA↔引擎桥接状态：告诉 App 当前 SA 已用到引擎的哪些系统。"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def engine_script() -> str:
    d = ROOT / "dgtf_engine" / "dgtf_v2" / "engine"
    best = None
    best_v = ()
    try:
        for p in d.glob("Meta-DGTF-V*.py"):
            m = re.search(r"V(\d+(?:\.\d+)*)", p.name)
            v = tuple(int(x) for x in m.group(1).split(".")) if m else ()
            if v > best_v:
                best_v, best = v, p
    except Exception:
        best = None
    return str(best.relative_to(ROOT)) if best else ""


def _module_ok(path: str) -> bool:
    try:
        __import__(path)
        return True
    except Exception:
        return False


def status() -> dict:
    from . import params as p
    st = p.describe()
    st.update({
        "sa_package": "dgtf_engine/sa",
        "engine_script": engine_script(),
        "engine_runner": _module_ok("dgtf_app.engine_runner"),
        "outputs_index": _module_ok("dgtf_app.outputs_index"),
        "chat_style_mounted": (Path(__file__).with_name("chat_style.py")).is_file(),
        "model_wiring": ["agent_loop._engine_model",
                         "backend_impls._engine_chat_model"],
    })
    return st
