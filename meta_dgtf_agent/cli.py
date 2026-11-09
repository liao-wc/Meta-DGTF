# -*- coding: utf-8 -*-
"""Meta-DGTF-Agent 第一版 CLI：默认 dry-run，只验证内核链路。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .adapters import V2PlaneBridge
from .contracts import AgentGoal
from .kernel import AgentKernel
from .memory import JsonlMemory
from .runtime import DryRunExecutor
from .scheduler import Budget


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Meta-DGTF-Agent kernel (skeleton)")
    ap.add_argument("--goal", required=True)
    ap.add_argument("--checkpoint", default=".agent_state/checkpoint.json")
    ap.add_argument("--events", default=".agent_state/events.jsonl")
    ap.add_argument("--memory", default=".agent_state/memory.jsonl")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--max-steps", type=int, default=8)
    ap.add_argument("--dry-run", action="store_true", default=True)
    args = ap.parse_args(argv)
    plan = V2PlaneBridge.build_plan(AgentGoal(question=args.goal,
                                              max_steps=args.max_steps))
    kernel = AgentKernel(
        DryRunExecutor(),
        plan,
        memory=JsonlMemory(args.memory),
        budget=Budget(max_steps=args.max_steps),
        checkpoint_path=args.checkpoint,
        event_path=args.events,
    )
    state = kernel.resume() if args.resume else kernel.run()
    print(json.dumps(state.to_dict(), ensure_ascii=False, indent=2))
    return 0 if state.status.value == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
