# -*- coding: utf-8 -*-
"""真实 V2Executor smoke：只跑 0 层一圈，验证 API/适配链路。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN = Path(r"D:\Meta-DGTF-道生三阶模型")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_engine"))

from dgtf_v2.runtime import V2LLM
from meta_dgtf_agent.v2_loader import load_v2_executor


def main() -> int:
    import os
    if os.getenv("DGTF_SMOKE_LIVE", "0") != "1":
        print("SKIPPED: set DGTF_SMOKE_LIVE=1 to run real V2 LLM smoke")
        return 0
    config = {
        "api": {"timeout": 90, "max_retries": 1},
        "web_search": {"enabled": False},
        "scheduler": {"v2": {"prompt_chain": False,
                              "layer_internal": False}},
        "actions": {"all_v2": False},
        "runtime": {"web": "off", "thinking": "off"},
    }
    llm = V2LLM(config, root=MAIN, thinking="disabled")
    _use_v1 = os.getenv("DGTF_SMOKE_NATIVE", "0") != "1"
    ex = load_v2_executor(project_root=ROOT, llm=llm,
                          use_v1_prompts=_use_v1)
    ctx = {"question": "1+1等于几？", "fact_hint": "2",
           "round_total": 1, "web": "off", "thinking": "off"}
    out = ex.execute("0", 1, ctx)
    print(json.dumps({
        "ok": True,
        "keys": sorted(list(out.keys()))[:30],
        "calls": int(getattr(llm, "total_calls", 0)),
        "tokens": int(getattr(llm, "total_tokens", 0)),
        "rendered_chars": len(str(out.get("rendered") or "")),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
