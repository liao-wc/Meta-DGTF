# -*- coding: utf-8 -*-
"""真实 V2 + AgentKernel 四阶段 smoke（默认不跑，需显式开关）。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN = Path(r"D:\Meta-DGTF-道生三阶模型")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_engine"))

from dgtf_v2.runtime import V2LLM
from meta_dgtf_agent.contracts import AgentGoal
from meta_dgtf_agent.executors import V2StandaloneExecutorAdapter
from meta_dgtf_agent.kernel import AgentKernel
from meta_dgtf_agent.memory import NullMemory
from meta_dgtf_agent.scheduler import AgentPlan, Budget
from meta_dgtf_agent.v2_loader import load_v2_executor


def main() -> int:
    if os.getenv("DGTF_SMOKE_LIVE", "0") != "1":
        print("SKIPPED: set DGTF_SMOKE_LIVE=1 to run real Agent+V2 smoke")
        return 0
    config = {"api": {"timeout": 90, "max_retries": 1},
              "web_search": {"enabled": False},
              "scheduler": {"v2": {"prompt_chain": False,
                                    "layer_internal": False}},
              "actions": {"all_v2": False},
              "runtime": {"web": "off", "thinking": "off"}}
    llm = V2LLM(config, root=MAIN, thinking="disabled")
    ex = load_v2_executor(project_root=ROOT, llm=llm,
                          use_v1_prompts=False)
    adapter = V2StandaloneExecutorAdapter(ex, {"0": 1, "1": 1, "both": 1, "all": 1})
    goal = AgentGoal(question="1+1等于几？", max_steps=4)
    plan = AgentPlan.four_phase(goal)
    with tempfile.TemporaryDirectory() as td:
        kernel = AgentKernel(adapter, plan, memory=NullMemory(),
                             budget=Budget(max_steps=4),
                             checkpoint_path=Path(td) / "ckpt.json",
                             event_path=Path(td) / "events.jsonl")
        state = kernel.run()
    print(json.dumps({
        "ok": state.status.value == "done",
        "status": state.status.value,
        "steps": [o.step_id for o in state.outcomes],
        "summaries": [o.summary[:80] for o in state.outcomes],
        "calls": int(getattr(llm, "total_calls", 0)),
        "tokens": int(getattr(llm, "total_tokens", 0)),
    }, ensure_ascii=False))
    return 0 if state.status.value == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
