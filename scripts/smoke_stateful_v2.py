# -*- coding: utf-8 -*-
"""真实 V2 + V1式状态机团队 smoke（默认不跑）。"""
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
from meta_dgtf_agent.executors import V2StandaloneExecutorAdapter
from meta_dgtf_agent.team import StatefulChainTeam
from meta_dgtf_agent.v2_loader import load_v2_executor


def main() -> int:
    if os.getenv("DGTF_SMOKE_LIVE", "0") != "1":
        print("SKIPPED: set DGTF_SMOKE_LIVE=1 to run real stateful V2 smoke")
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
    adapter = V2StandaloneExecutorAdapter(ex, {"0": 1, "1": 1,
                                               "both": 1, "all": 1})
    _rounds = max(1, int(os.getenv("DGTF_SMOKE_ROUNDS", "1") or 1))
    with tempfile.TemporaryDirectory() as td:
        team = StatefulChainTeam(
            {p: adapter for p in ("0", "1", "both", "all")},
            rounds=_rounds,
            checkpoint_path=Path(td) / "chain.json",
        )
        out = team.run("1+1等于几？")
    print(json.dumps({
        "ok": out["total"].get("status") == "done",
        "rounds": out.get("rounds"),
        "round_index": out.get("round_index"),
        "chain_order": out["chain_order"],
        "executed": out["state_machine"].get("executed"),
        "status": out["total"].get("status"),
        "calls": int(getattr(llm, "total_calls", 0)),
        "tokens": int(getattr(llm, "total_tokens", 0)),
    }, ensure_ascii=False))
    return 0 if out["total"].get("status") == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
